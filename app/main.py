import json
import time
import uuid
import hmac
import logging
import os
from typing import Any, Dict, List, Optional, Tuple

from fastapi import FastAPI, HTTPException, Header, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.middleware.base import BaseHTTPMiddleware

from .schemas import (
    ChatCompletionRequest,
    DirectClaudeRequest,
    DirectClaudeResponse,
    AnthropicMessagesRequest,
    ModelListResponse,
    ModelObject,
)
from .utils import call_claude_cli_sync
from .concurrency import run_cli_async

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper())
logger = logging.getLogger("claude-api-wrapper")

# --- Config ---
WRAPPER_API_KEY = os.getenv("WRAPPER_API_KEY", "").strip()
ALLOW_ORIGINS = os.getenv("CORS_ORIGINS", "*").split(",")
RATE_LIMIT = os.getenv("RATE_LIMIT", "")  # e.g. "100/minute"; empty disables
MAX_BODY_BYTES = int(os.getenv("MAX_BODY_BYTES", str(1024 * 1024)))

app = FastAPI(
    title="Claude CLI API Gateway",
    description=(
        "OpenAI/Anthropic-compatible API gateway around Claude Code CLI headless mode. "
        "Single-user enterprise seat: keep scoped to your own subscription."
    ),
    version="1.0.0",
)


# ---------- middleware: request ID ----------
class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:24]
        request.state.request_id = rid
        import time as _t
        start = _t.time()
        try:
            response = await call_next(request)
        finally:
            duration_ms = round((_t.time() - start) * 1000, 2)
            logger.info(
                "request method=%s path=%s status=%s duration_ms=%s rid=%s",
                request.method, request.url.path, response.status_code,
                duration_ms, rid,
            )
        response.headers["x-request-id"] = rid
        return response


# ---------- middleware: body size limit ----------
class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.method in ("POST", "PUT", "PATCH"):
            cl = request.headers.get("content-length")
            if cl is not None:
                try:
                    if int(cl) > MAX_BODY_BYTES:
                        return JSONResponse(status_code=413, content={"error": {"message": "Payload too large"}})
                except ValueError:
                    pass
        return await call_next(request)


# ---------- CORS ----------
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOW_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------- app middlewares ----------
app.add_middleware(BodySizeLimitMiddleware)
app.add_middleware(RequestIDMiddleware)

# ---------- API key verification (constant-time) ----------
def verify_api_key(
    authorization: Optional[str] = Header(default=None),
    x_api_key: Optional[str] = Header(default=None),
):
    if not WRAPPER_API_KEY:
        return True
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    elif x_api_key:
        token = x_api_key.strip()
    if not token or not hmac.compare_digest(token, WRAPPER_API_KEY):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")
    return True


# ---------- helpers ----------
def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)

def _usage_from_texts(prompt: str, completion: str) -> Dict[str, int]:
    pt = _estimate_tokens(prompt)
    ct = _estimate_tokens(completion)
    return {"prompt_tokens": pt, "completion_tokens": ct, "total_tokens": pt + ct}

def _extract_text_from_cli_result(result: Dict[str, Any]) -> str:
    if result.get("structured_output") is not None:
        so = result["structured_output"]
        if isinstance(so, str):
            return so
        for key in ("response", "text", "content", "answer", "message", "result"):
            if isinstance(so, dict) and key in so and isinstance(so[key], str):
                return so[key]
        return json.dumps(so, ensure_ascii=False)
    for key in ("result", "text", "output"):
        if isinstance(result.get(key), str):
            return result[key]
    return ""

def _build_tool_schema(tools: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["final", "tool_call"]},
            "content": {"type": "string"},
            "tool_calls": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "arguments": {"type": "object", "additionalProperties": True},
                    },
                    "required": ["name", "arguments"],
                    "additionalProperties": False,
                },
            },
        },
        "required": ["action", "content", "tool_calls"],
        "additionalProperties": False,
    }

def _format_tools_for_prompt(tools: List[Dict[str, Any]]) -> str:
    lines = [
        "You have access to the following tools. To use a tool respond with action='tool_call' and fill tool_calls. Otherwise respond action='final' with your answer in content.",
        "",
        "TOOLS:",
    ]
    for t in tools:
        fn = t.get("function", t)
        name = fn.get("name", "")
        desc = fn.get("description", "")
        params = fn.get("parameters", {})
        lines.append(f"- {name}: {desc}")
        lines.append(f"  parameters: {json.dumps(params, ensure_ascii=False)}")
    lines.append("")
    lines.append("When calling tools, arguments must be a JSON object matching parameters.")
    lines.append("If no tool needed: action='final', content='answer', tool_calls=[].")
    return "\n".join(lines)

def _err(msg: str, status: int = 502) -> HTTPException:
    return HTTPException(status_code=status, detail=msg)

def _cli_error_to_http(result: Dict[str, Any]) -> HTTPException:
    msg = result.get("error_message") or "Claude CLI error"
    return _err(msg, 502)

async def _run_cli(prompt: str, payload: str, json_schema: Optional[Dict[str, Any]], model: Optional[str], timeout: Optional[int]) -> Dict[str, Any]:
    def fn() -> Dict[str, Any]:
        return call_claude_cli_sync(
            prompt=prompt,
            payload=payload,
            json_schema=json_schema,
            model=model,
            timeout=timeout,
        )
    return await run_cli_async(fn)

# ---------- messages -> prompt conversion ----------
def messages_to_prompt(messages: List[Dict[str, Any]]) -> Tuple[str, str]:
    system_parts: List[str] = []
    conversation_parts: List[str] = []
    for msg in messages:
        role = (msg.get("role") or "user").lower()
        content = msg.get("content")
        if isinstance(content, list):
            chunks: List[str] = []
            for block in content:
                if isinstance(block, dict):
                    if block.get("type") == "text":
                        chunks.append(block.get("text", ""))
                    elif block.get("type") == "tool_result":
                        chunks.append(f"[tool_result id={block.get('tool_use_id','')}] {block.get('content', '')}")
                    else:
                        chunks.append(json.dumps(block, ensure_ascii=False))
            content_str = "\n".join([c for c in chunks if c])
        elif content is None:
            if msg.get("tool_calls"):
                content_str = json.dumps(msg["tool_calls"], ensure_ascii=False)
            else:
                content_str = ""
        else:
            content_str = str(content)
        if role == "system":
            if content_str:
                system_parts.append(content_str)
        elif role == "user":
            conversation_parts.append(f"User: {content_str}")
        elif role == "assistant":
            if msg.get("tool_calls"):
                tc_text = json.dumps(msg["tool_calls"], ensure_ascii=False)
                conversation_parts.append(f"Assistant: {content_str}\n[tool_calls]: {tc_text}")
            else:
                conversation_parts.append(f"Assistant: {content_str}")
        else:
            conversation_parts.append(f"{role.capitalize()}: {content_str}")
    system_prompt = "\n\n".join(system_parts).strip() or "You are a helpful AI assistant."
    payload = "\n\n".join(conversation_parts).strip()
    return system_prompt, payload

# ---------- endpoints ----------
@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/")
async def root():
    return {
        "name": "Claude CLI API Gateway",
        "status": "ok",
        "endpoints": [
            "POST /v1/chat/completions",
            "POST /v1/completions",
            "POST /v1/messages",
            "POST /v1/responses",
            "POST /v1/embeddings",
            "POST /v1/complete",
            "GET /v1/models",
            "GET /health",
        ],
        "notes": "Headless Claude Code CLI via authenticated subscription. Single-user seat.",
    }

@app.get("/v1/models")
async def list_models(_: bool = Depends(verify_api_key)):
    models = ["claude-cli", "claude-sonnet-4-5", "claude-opus-4-1", "claude-haiku-4-5"]
    return ModelListResponse(data=[ModelObject(id=m) for m in models])

@app.post("/v1/chat/completions")
async def chat_completions(req: ChatCompletionRequest, _: bool = Depends(verify_api_key)):
    system_prompt, user_payload = messages_to_prompt([m.model_dump() for m in req.messages])
    json_schema = None
    tools = [t.model_dump() if hasattr(t, "model_dump") else t for t in (req.tools or [])]
    if tools:
        system_prompt = system_prompt + "\n\n" + _format_tools_for_prompt(tools)
        json_schema = _build_tool_schema(tools)
    if req.response_format and isinstance(req.response_format, dict):
        rf = req.response_format
        if rf.get("type") == "json_schema":
            js = rf.get("json_schema", {})
            json_schema = js.get("schema", json_schema)
            system_prompt += "\n\nReturn a JSON object that matches the requested schema."
        elif rf.get("type") == "json_object":
            system_prompt += "\n\nReturn a valid JSON object."
    result = await _run_cli(system_prompt, user_payload, json_schema, req.model, None)
    if result.get("is_error"):
        raise _cli_error_to_http(result)
    if tools and isinstance(result.get("structured_output"), dict):
        so = result["structured_output"]
        action = so.get("action")
        tool_calls_out = so.get("tool_calls") or []
        content_out = so.get("content") or ""
        if action == "tool_call" and tool_calls_out:
            tc = []
            for call in tool_calls_out:
                tc.append({
                    "id": f"call_{uuid.uuid4().hex[:24]}",
                    "type": "function",
                    "function": {
                        "name": call.get("name", ""),
                        "arguments": json.dumps(call.get("arguments", {}), ensure_ascii=False),
                    },
                })
            message = {"role": "assistant", "content": None, "tool_calls": tc}
            choice = {"index": 0, "message": message, "finish_reason": "tool_calls"}
            return {
                "id": f"chatcmpl-{uuid.uuid4().hex[:24]}",
                "object": "chat.completion",
                "created": int(time.time()),
                "model": req.model or "claude-cli",
                "choices": [choice],
                "usage": _usage_from_texts(system_prompt + "\n" + user_payload, ""),
            }
        completion = content_out or _extract_text_from_cli_result(result)
    else:
        completion = _extract_text_from_cli_result(result)
    created = int(time.time())
    resp_id = f"chatcmpl-{uuid.uuid4().hex[:24]}"
    usage = _usage_from_texts(system_prompt + "\n" + user_payload, completion)
    if req.stream:
        async def sse_stream():
            text = completion or ""
            chunk_size = max(1, min(len(text), 20))
            for i in range(0, len(text), chunk_size):
                chunk = {
                    "id": resp_id,
                    "object": "chat.completion.chunk",
                    "created": created,
                    "model": req.model or "claude-cli",
                    "choices": [{
                        "index": 0,
                        "delta": {"content": text[i:i + chunk_size]},
                        "finish_reason": None,
                    }],
                }
                yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"
            final = {
                "id": resp_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": req.model or "claude-cli",
                "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            }
            yield f"data: {json.dumps(final, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"
        return StreamingResponse(sse_stream(), media_type="text/event-stream")
    return {
        "id": resp_id,
        "object": "chat.completion",
        "created": created,
        "model": req.model or "claude-cli",
        "choices": [{
            "index": 0,
            "message": {"role": "assistant", "content": completion},
            "finish_reason": "stop",
        }],
        "usage": usage,
        "x_claude": {
            "total_cost_usd": result.get("total_cost_usd"),
            "session_id": result.get("session_id"),
            "duration_sec": result.get("execution_duration_sec"),
        },
    }

@app.post("/v1/completions")
async def completions(body: Dict[str, Any], _: bool = Depends(verify_api_key)):
    prompt = body.get("prompt", "")
    if isinstance(prompt, list):
        prompt = "\n".join(prompt)
    model = body.get("model", "claude-cli")
    result = await _run_cli("Complete the following request.", prompt, None, model, None)
    if result.get("is_error"):
        raise _cli_error_to_http(result)
    text = _extract_text_from_cli_result(result)
    return {
        "id": f"cmpl-{uuid.uuid4().hex[:24]}",
        "object": "text_completion",
        "created": int(time.time()),
        "model": model,
        "choices": [{"text": text, "index": 0, "logprobs": None, "finish_reason": "stop"}],
        "usage": _usage_from_texts(prompt, text),
    }

@app.post("/v1/messages")
async def anthropic_messages(req: AnthropicMessagesRequest, _: bool = Depends(verify_api_key)):
    system_prompt = req.system or "You are a helpful AI assistant."
    parts: List[str] = []
    for m in req.messages:
        role = m.role
        content = m.content
        if isinstance(content, list):
            text_parts = []
            for block in content:
                if isinstance(block, dict):
                    if block.get("type") == "text":
                        text_parts.append(str(block.get("text", "")))
                    elif block.get("type") == "tool_result":
                        text_parts.append(f"[tool_result:{block.get('tool_use_id','')}] {block.get('content','')}")
                    else:
                        text_parts.append(json.dumps(block, ensure_ascii=False))
            content_str = "\n".join([t for t in text_parts if t])
        else:
            content_str = str(content)
        parts.append(f"{role.capitalize()}: {content_str}")
    payload = "\n".join(parts)
    json_schema = None
    tools = req.tools or []
    if tools:
        tool_lines = ["You have access to these tools. Respond in JSON with action/content/tool_calls as specified."]
        for t in tools:
            tool_lines.append(f"- {t.get('name')}: {t.get('description','')}")
            tool_lines.append(f"  input_schema: {json.dumps(t.get('input_schema',{}), ensure_ascii=False)}")
        system_prompt = system_prompt + "\n\n" + "\n".join(tool_lines)
        json_schema = _build_tool_schema([{"type":"function","function":{"name":t.get("name"),"description":t.get("description",""),"parameters":t.get("input_schema",{})}} for t in tools])
    result = await _run_cli(system_prompt, payload, json_schema, req.model, None)
    if result.get("is_error"):
        raise _cli_error_to_http(result)
    content_blocks: List[Dict[str, Any]] = []
    stop_reason = "end_turn"
    if tools and isinstance(result.get("structured_output"), dict):
        so = result["structured_output"]
        if so.get("action") == "tool_call" and so.get("tool_calls"):
            stop_reason = "tool_use"
            if so.get("content"):
                content_blocks.append({"type": "text", "text": so["content"]})
            for call in so["tool_calls"]:
                content_blocks.append({
                    "type": "tool_use",
                    "id": f"toolu_{uuid.uuid4().hex[:24]}",
                    "name": call.get("name", ""),
                    "input": call.get("arguments", {}),
                })
        else:
            text = so.get("content") or _extract_text_from_cli_result(result)
            content_blocks.append({"type": "text", "text": text})
    else:
        text = _extract_text_from_cli_result(result)
        content_blocks.append({"type": "text", "text": text})
    return {
        "id": f"msg_{uuid.uuid4().hex[:24]}",
        "type": "message",
        "role": "assistant",
        "model": req.model or "claude-cli",
        "content": content_blocks,
        "stop_reason": stop_reason,
        "usage": {"input_tokens": 0, "output_tokens": 0},
        "x_claude": {
            "total_cost_usd": result.get("total_cost_usd"),
            "session_id": result.get("session_id"),
        },
    }

@app.post("/v1/responses")
async def responses_api(req_body: Dict[str, Any]):
    input_data = req_body.get("input")
    if isinstance(input_data, str):
        input_data = [input_data]
    messages = []
    for item in input_data or []:
        if isinstance(item, str):
            messages.append({"role": "user", "content": item})
        elif isinstance(item, dict):
            msgs = item.get("messages") or item.get("content")
            if msgs:
                for m in msgs:
                    messages.append({"role": m.get("role", "user"), "content": m.get("content", "")})
    if not messages:
        messages = [{"role": "user", "content": ""}]
    system_prompt, user_payload = messages_to_prompt(messages)
    result = await _run_cli(system_prompt, user_payload, None, req_body.get("model"), None)
    if result.get("is_error"):
        raise _cli_error_to_http(result)
    text = _extract_text_from_cli_result(result)
    resp_id = f"resp_{uuid.uuid4().hex[:24]}"
    return {
        "id": resp_id,
        "object": "response",
        "created_at": int(time.time()),
        "status": "completed",
        "model": req_body.get("model", "claude-cli"),
        "output": [{
            "type": "message",
            "id": f"msg_{uuid.uuid4().hex[:24]}",
            "role": "assistant",
            "content": [{"type": "output_text", "text": text}],
        }],
        "usage": _usage_from_texts(system_prompt + "\n" + user_payload, text),
    }

def _hash_embedding(text: str, dim: int = 8) -> List[float]:
    seed = 0
    for ch in text:
        seed = (seed * 31 + ord(ch)) % (2 ** 32)
    vector = []
    for _ in range(dim):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        vector.append(round((seed % 10000) / 10000.0, 4))
    return vector

@app.post("/v1/embeddings")
async def embeddings(req_body: Dict[str, Any]):
    input_data = req_body.get("input")
    if isinstance(input_data, str):
        input_data = [input_data]
    if not isinstance(input_data, list) or not all(isinstance(x, str) for x in input_data):
        raise _err("input must be a string or list of strings", 400)
    dim = int(req_body.get("dimensions", 8) or 8)
    data = [_hash_embedding(x, dim) for x in input_data]
    return {
        "object": "list",
        "data": [{"object": "embedding", "index": i, "embedding": vec} for i, vec in enumerate(data)],
        "model": req_body.get("model", "claude-cli"),
        "usage": {"total_tokens": sum(len(x) for x in input_data)},
    }

@app.post("/v1/complete", response_model=DirectClaudeResponse)
async def direct_complete(req: DirectClaudeRequest, _: bool = Depends(verify_api_key)):
    result = await _run_cli(req.prompt, req.payload, req.json_schema, req.model, req.timeout)
    if result.get("is_error"):
        raise _cli_error_to_http(result)
    output = result.get("structured_output") if result.get("structured_output") is not None else result.get("result", "")
    return DirectClaudeResponse(
        output=output,
        total_cost_usd=result.get("total_cost_usd"),
        session_id=result.get("session_id"),
        is_error=False,
    )

