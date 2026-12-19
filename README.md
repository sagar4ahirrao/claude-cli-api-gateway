# claude-cli-api-gateway

**Turn your Claude CLI subscription into a standard AI API.**

> GitHub: https://github.com/sagar4ahirrao/claude-cli-api-gateway

An OpenAI/Anthropic-compatible API gateway that wraps **Claude Code CLI headless mode** (`claude -p`) so LangChain, OpenAI SDK, agent frameworks, and any standard AI app can call your **Claude Enterprise/Pro seat** through a clean HTTP API.

[![PyPI](https://img.shields.io/pypi/v/claude-api-wrapper)](https://pypi.org/project/claude-api-wrapper/)
[![Docker](https://img.shields.io/badge/docker-sagar4ahirrao%2Fclaude--cli--api--gateway-2496ED)](https://hub.docker.com/r/sagar4ahirrao/claude-cli-api-gateway)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](./LICENSE)

> **Scope:** Built for your own authenticated Claude seat (personal/internal use). Do **not** expose as a shared public proxy for other users.

---

## Why this exists

Claude Code is powerful, but many tools expect an OpenAI-style API. This project bridges that gap:

- ✅ **Drop-in API shape** for standard AI apps (`/v1/chat/completions`, `/v1/messages`, etc.)
- ✅ **Uses your Claude CLI login/subscription** (no `ANTHROPIC_API_KEY` passthrough)
- ✅ **Headless + safe defaults** (`--tools ""`, `--no-session-persistence`, JSON output)
- ✅ **Agent-friendly** (tool-calling translation, streaming SSE, structured JSON schema)
- ✅ **Deployable** (Docker + pip package)

---

## 30-second Quickstart

```bash
# 1) Authenticate Claude CLI once
claude /login

# 2) Install & run
pip install claude-api-wrapper
cli-gateway
 # optional: cli-gateway --host 0.0.0.0 --port 8000 --host 0.0.0.0 --port 8000
```

Test it:

```bash
curl http://localhost:8000/health
```

**Docker:**

```bash
docker pull sagar4ahirrao/claude-cli-api-gateway:latest
docker run -p 8000:8000 \
  -v ~/.claude:/home/appuser/.claude \
  -v ~/.config/claude:/home/appuser/.config/claude \
  sagar4ahirrao/claude-cli-api-gateway:latest
```

---

## Integrate anywhere (3 ways)

### 1) OpenAI-compatible (recommended for most apps/agents)

Point any OpenAI-compatible client to this gateway:

- **Base URL:** `http://localhost:8000/v1`
- **API key:** your `WRAPPER_API_KEY` (any value if you didn't set one)
- **Model:** `claude-cli` (or any name; gateway maps to Claude CLI)

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:8000/v1",
    api_key="your-wrapper-api-key",
)

resp = client.chat.completions.create(
    model="claude-cli",
    messages=[{"role": "user", "content": "Summarize: checkout fails with 502 on retry."}],
)
print(resp.choices[0].message.content)
```

Works with **LangChain, LlamaIndex, CrewAI, AutoGen, OpenAI SDK, LiteLLM-style clients**, and most agent frameworks.

### 2) Anthropic Messages API compatible

```python
import anthropic

client = anthropic.Anthropic(
    base_url="http://localhost:8000",
    api_key="your-wrapper-api-key",
)

msg = client.messages.create(
    model="claude-cli",
    max_tokens=256,
    messages=[{"role": "user", "content": "Hello!"}],
)
print(msg.content[0].text)
```

### 3) Direct simple endpoint (custom integrations)

```bash
curl -X POST http://localhost:8000/v1/complete   -H "Authorization: Bearer your-wrapper-api-key"   -H "Content-Type: application/json"   -d '{"prompt":"Classify the issue","payload":"Checkout throws HTTP 502","json_schema":{"type":"object","properties":{"category":{"type":"string"}},"required":["category"]}}'
```

---

## What it supports

| Endpoint | Compatibility | What it's for |
|---|---|---|
| `POST /v1/chat/completions` | OpenAI | Chat, SSE streaming, tools/tool_calls, `response_format` JSON schema |
| `POST /v1/completions` | OpenAI legacy | Prompt completions |
| `POST /v1/messages` | Anthropic | Anthropic Messages API shape |
| `POST /v1/responses` | OpenAI Responses (subset) | Simple response API workflows |
| `POST /v1/embeddings` | OpenAI | Local deterministic utility embeddings (non-semantic) |
| `POST /v1/complete` | Direct | Raw prompt+payload+schema passthrough |
| `GET /v1/models` | OpenAI | Model listing |
| `GET /health` | Ops | Health check |

---

## How it works

Each request is executed as a stateless headless Claude CLI call:

```bash
echo "<payload>" | claude -p "<prompt>" \
  --tools "" \
  --no-session-persistence \
  --output-format json \
  --json-schema '<schema>'
```

The gateway parses the CLI JSON envelope (`is_error`, `structured_output`, `session_id`, `total_cost_usd`) and returns a standard API response.

```text
Your App / Agent Framework
        │  (OpenAI or Anthropic API format)
        ▼
Claude CLI API Gateway (FastAPI)
        │  subprocess (headless claude -p)
        ▼
Claude Code CLI (your authenticated subscription)
```

---

## Prerequisites

- **Python** 3.10+
- **Node.js** 18+ (for Claude Code CLI)
- **Claude Code CLI** installed + authenticated
- **Docker** (optional)

```bash
npm install -g @anthropic-ai/claude-code
claude --version
```

Authenticate once (and make sure `ANTHROPIC_API_KEY` is not set):

```powershell
Remove-Item Env:\ANTHROPIC_API_KEY -ErrorAction SilentlyContinue
claude
# then run /login
```

For unattended CI/Docker, use `CLAUDE_CODE_OAUTH_TOKEN` (do **not** set `ANTHROPIC_API_KEY`).

---

## Setup

### Local (recommended for dev)

```powershell
cd claude-api-wrapper
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
copy .env.example .env
# set WRAPPER_API_KEY in .env
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### Docker (deploy + login + start inference)

**Step 1 — Authenticate Claude on the host (once):**
```bash
npm install -g @anthropic-ai/claude-code
claude
# run: /login   (Enterprise/Pro account)
```
This creates auth config in `~/.claude/` (and sometimes `~/.config/claude/`).

**Step 2 — Run the gateway container (mount auth):**
```bash
docker pull sagar4ahirrao/claude-cli-api-gateway:latest

docker run -d --name claude-gateway   -p 8000:8000   -e WRAPPER_API_KEY=change-me   -e CLAUDE_TIMEOUT=300   -v ~/.claude:/home/appuser/.claude   -v ~/.config/claude:/home/appuser/.config/claude   sagar4ahirrao/claude-cli-api-gateway:latest
```

**Step 3 — Test inference API:**
```bash
curl http://localhost:8000/health

curl -X POST http://localhost:8000/v1/chat/completions   -H "Authorization: Bearer change-me"   -H "Content-Type: application/json"   -d '{"model":"claude-cli","messages":[{"role":"user","content":"Hello"}]}'
```

**Headless/CI option (no mounted login):** pass `CLAUDE_CODE_OAUTH_TOKEN` as env var (do not set `ANTHROPIC_API_KEY`).
```bash
docker run -d -p 8000:8000   -e WRAPPER_API_KEY=change-me   -e CLAUDE_CODE_OAUTH_TOKEN=<your-token>   sagar4ahirrao/claude-cli-api-gateway:latest
```

**From source (docker compose):**
```bash
cd claude-api-wrapper
cp .env.example .env
docker compose up -d --build
```

---

## Configuration

| Env var | Default | Description |
|---|---:|---|
| `WRAPPER_API_KEY` | empty | Protects the gateway (`Authorization: Bearer ...` or `x-api-key`) |
| `CORS_ORIGINS` | `*` | Allowed CORS origins (comma-separated) |
| `MAX_BODY_BYTES` | `1048576` | Max request size |
| `CLAUDE_BIN` | `claude` | Claude CLI binary path |
| `CLAUDE_TIMEOUT` | `300` | Per-request timeout (seconds) |
| `MAX_CLI_CONCURRENCY` | `4` | Max parallel CLI subprocesses |
| `LOG_LEVEL` | `INFO` | Log level |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | Used by `python -m app` |

---

## Examples

### Structured output (direct endpoint)

```bash
curl -X POST http://localhost:8000/v1/complete \
  -H "Authorization: Bearer your-wrapper-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Classify the issue and summarize it.",
    "payload": "{\"ticket\": \"Checkout throws HTTP 502 on retry\"}",
    "json_schema": {
      "type":"object",
      "properties":{"category":{"type":"string"},"summary":{"type":"string"}},
      "required":["category","summary"]
    }
  }'
```

### LangChain

```python
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(
    base_url="http://localhost:8000/v1",
    api_key="your-wrapper-api-key",
    model="claude-cli",
)
print(llm.invoke("Hello!").content)
```

### Anthropic Messages format

```bash
curl -X POST http://localhost:8000/v1/messages \
  -H "x-api-key: your-wrapper-api-key" \
  -H "Content-Type: application/json" \
  -d '{"model":"claude-cli","system":"You are helpful.","messages":[{"role":"user","content":"Hello"}]}'
```

---

## Customization & options

### CLI options
```bash
claude-gateway --help

claude-gateway serve   --host 0.0.0.0   --port 8000   --model sonnet   --timeout 300   --max-concurrency 4   --api-key change-me   --mcp-config ./mcp.json   --tools ""
```

### Model selection
- Pass `model` in API requests (`sonnet`, `opus`, `haiku`, or full Claude model id).
- Or set default at startup: `claude-gateway --model sonnet` or env `CLAUDE_MODEL=sonnet`.
- OpenAI-style unknown names (e.g. `gpt-4o`) fall back to the default Claude CLI model.

### MCP / tools (advanced)
Default is safe headless mode (`--tools ""`). To enable MCP/tools:

```bash
# Enable MCP config
claude-gateway --mcp-config ./mcp.json --tools default

# Or via env
set CLAUDE_MCP_CONFIG=./mcp.json
set CLAUDE_TOOLS=default
claude-gateway
```

> Note: enabling tools/MCP gives the CLI agent capabilities beyond plain completion. Use only in trusted environments.

## Python examples (Agents / RAG / Apps)

Set these once:
```python
BASE_URL = "http://localhost:8000/v1"
API_KEY = "change-me"   # WRAPPER_API_KEY
MODEL = "claude-cli"    # or sonnet / opus / haiku
```

### 1) Simple chat app (OpenAI SDK)
```python
from openai import OpenAI
client = OpenAI(base_url=BASE_URL, api_key=API_KEY)
resp = client.chat.completions.create(
    model=MODEL,
    messages=[{"role":"system","content":"You are a helpful assistant."},
              {"role":"user","content":"Explain RAG in 3 bullets."}],
)
print(resp.choices[0].message.content)
```

### 2) RAG with LangChain (FAISS)
```python
from langchain_openai import ChatOpenAI
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate

llm = ChatOpenAI(base_url="http://localhost:8000/v1", api_key="change-me", model="claude-cli")
emb = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")  # local retrieval embeddings

docs = [Document(page_content="Refund policy: refunds are allowed within 30 days."),
        Document(page_content="Support hours: 9am-5pm IST, Mon-Fri.")]
chunks = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50).split_documents(docs)
vs = FAISS.from_documents(chunks, emb)
retriever = vs.as_retriever(k=3)

question = "Can I get a refund after 10 days?"
context = "\n".join(d.page_content for d in retriever.invoke(question))
prompt = ChatPromptTemplate.from_template("Answer using only context.\n\nContext:\n{context}\n\nQuestion: {question}")
print((prompt | llm).invoke({"context": context, "question": question}).content)
```

### 3) Agent loop with tool calling
```python
import json
from openai import OpenAI
client = OpenAI(base_url="http://localhost:8000/v1", api_key="change-me")

tools = [{"type":"function","function":{"name":"get_weather","description":"Get weather for a city",
  "parameters":{"type":"object","properties":{"city":{"type":"string"}},"required":["city"]}}}]

def get_weather(city: str):
    return {"city": city, "temp_c": 31, "condition": "clear"}  # replace with real tool

messages = [{"role":"user","content":"What's the weather in Pune?"}]
resp = client.chat.completions.create(model="claude-cli", messages=messages, tools=tools)
msg = resp.choices[0].message

if msg.tool_calls:
    messages.append({"role":"assistant","tool_calls":[tc.model_dump() for tc in msg.tool_calls]})
    for tc in msg.tool_calls:
        result = get_weather(**json.loads(tc.function.arguments))
        messages.append({"role":"tool","tool_call_id":tc.id,"name":tc.function.name,"content":json.dumps(result)})
    final = client.chat.completions.create(model="claude-cli", messages=messages)
    print(final.choices[0].message.content)
else:
    print(msg.content)
```

### 4) Multi-agent (planner + executor)
```python
from openai import OpenAI
client = OpenAI(base_url="http://localhost:8000/v1", api_key="change-me")

def ask(system, user):
    r = client.chat.completions.create(model="claude-cli",
        messages=[{"role":"system","content":system},{"role":"user","content":user}])
    return r.choices[0].message.content

plan = ask("You are a planner. Return 3 short steps.", "Build a FAQ bot for refund policy")
result = ask("You are an executor. Follow the plan.", f"Plan:\n{plan}\n\nExecute step 1.")
print(result)
```

### 5) Structured extraction (/v1/complete)
```python
import requests
r = requests.post("http://localhost:8000/v1/complete",
  headers={"Authorization":"Bearer change-me"},
  json={
    "prompt":"Extract fields from the ticket.",
    "payload":"Checkout failed with HTTP 502 on retry after payment.",
    "json_schema":{"type":"object","properties":{"category":{"type":"string"},"severity":{"type":"string"},"summary":{"type":"string"}},"required":["category","severity","summary"]}
  })
print(r.json()["output"])
```

**Recommended pattern:** use this gateway as the Claude inference backend; keep your RAG store, embeddings, tools, and agent orchestration in your app.

## Production notes

- **Latency:** each request spawns a CLI process (great for internal tools/agents/batch jobs, not ultra-low-latency public APIs).
- **Concurrency:** bounded by `MAX_CLI_CONCURRENCY`; scale with multiple replicas behind a load balancer (each replica needs auth).
- **Tool calling:** real CLI tools are disabled (`--tools ""`) for safe completion semantics. Agentic frameworks that orchestrate tools client-side work via API tool-calling translation.
- **Privacy/logging:** `--no-session-persistence` avoids transcript accumulation; logs are metadata-focused.

---

## Build / Publish

```bash
python -m pip install --upgrade build twine
python -m build
twine check dist/*
# twine upload dist/*
```

---

## License

MIT — see [LICENSE](./LICENSE).