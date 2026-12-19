import json
import os
import subprocess
import time
import logging
import signal
import tempfile
import shutil
from typing import Dict, Any, Optional, List, Tuple

logger = logging.getLogger("claude-api")

# Defaults (safe headless mode). Can be overridden via env for advanced use.
DEFAULT_TOOLS = os.getenv("CLAUDE_TOOLS", "")                 # "" disables built-in tools
DEFAULT_MCP_CONFIG = os.getenv("CLAUDE_MCP_CONFIG", "")       # path or JSON for --mcp-config
SESSION_FLAG = "--no-session-persistence"
OUTPUT_FORMAT_FLAGS = ["--output-format", "json"]

# Env vars that must never leak into the child CLI process
BLOCKED_ENV_PREFIXES = ("ANTHROPIC_",)
BLOCKED_ENV_EXACT = {"OPENAI_API_KEY"}


def sanitize_env() -> Dict[str, str]:
    """Build child environment: strip ANTHROPIC_* so the CLI uses the authenticated login/OAuth."""
    env = {}
    for k, v in os.environ.items():
        if any(k.startswith(p) for p in BLOCKED_ENV_PREFIXES):
            continue
        if k in BLOCKED_ENV_EXACT:
            continue
        env[k] = v
    return env


# Model aliases accepted by API clients -> Claude CLI --model value
MODEL_ALIASES = {
    "claude-cli": None,          # use CLI default
    "default": None,
    "sonnet": "sonnet",
    "opus": "opus",
    "haiku": "haiku",
    "claude-sonnet-4-5": "sonnet",
    "claude-opus-4-1": "opus",
    "claude-haiku-4-5": "haiku",
    "claude-sonnet": "sonnet",
    "claude-opus": "opus",
    "claude-haiku": "haiku",
}


def sanitize_model(model: Optional[str]) -> Optional[str]:
    """Map user-facing model names to Claude CLI --model values.

    - Known aliases are mapped (sonnet/opus/haiku etc.)
    - Unknown OpenAI-style names (gpt-4o etc.) fall back to default
    - Explicit CLI model IDs containing ':' or full names are passed through if they look like Claude models
    """
    if not model:
        # env default
        env_model = os.getenv("CLAUDE_MODEL", "").strip()
        model = env_model or None
        if not model:
            return None
    m = model.strip()
    key = m.lower()
    if key in MODEL_ALIASES:
        return MODEL_ALIASES[key]
    # allow explicit claude model IDs (e.g. claude-sonnet-4-20250514) or CLI-accepted names
    if key.startswith("claude") or key in {"sonnet", "opus", "haiku"}:
        return m
    # ignore OpenAI/other placeholders
    return None


def call_claude_cli_sync(
    prompt: str,
    payload: str = "",
    json_schema: Optional[Dict[str, Any]] = None,
    model: Optional[str] = None,
    timeout: Optional[int] = None,
    cwd: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Execute Claude Code CLI headless as a single stateless request-response call.

    Flags are compliance-hardcoded per the headless pattern:
      claude -p <prompt> --tools "" --no-session-persistence --output-format json [--json-schema ...]
    stdin carries the payload; stdout JSON carries is_error/session_id/total_cost_usd/structured_output.
    """
    claude_bin = os.getenv("CLAUDE_BIN", "claude")
    default_timeout = int(os.getenv("CLAUDE_TIMEOUT", "300"))
    timeout = timeout or default_timeout

    command = [claude_bin, "-p", prompt]

    # Tools: default disabled for safe headless completion mode.
    # Set CLAUDE_TOOLS="default" (or a specific list) to enable tools; set CLAUDE_MCP_CONFIG for MCP servers.
    tools = os.getenv("CLAUDE_TOOLS", DEFAULT_TOOLS)
    mcp_config = os.getenv("CLAUDE_MCP_CONFIG", DEFAULT_MCP_CONFIG)
    if mcp_config:
        command.extend(["--mcp-config", mcp_config])
    # only pass --tools when explicitly set; empty string means disable
    command.extend(["--tools", tools])

    command.append(SESSION_FLAG)
    command.extend(OUTPUT_FORMAT_FLAGS)

    clean_model = sanitize_model(model)
    if clean_model:
        command.extend(["--model", clean_model])

    if json_schema:
        command.extend(["--json-schema", json.dumps(json_schema)])

    env = sanitize_env()
    workdir = cwd or tempfile.gettempdir()

    proc = None
    try:
        start = time.time()
        logger.info("cli call start model=%s schema=%s payload_chars=%s", clean_model, bool(json_schema), len(payload or ""))
        proc = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
            cwd=workdir,
            start_new_session=True,  # own process group so we can kill children on timeout
        )
        try:
            stdout, stderr = proc.communicate(input=payload or "", timeout=timeout)
        except subprocess.TimeoutExpired:
            # kill entire process group to avoid orphaned CLI children
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                proc.kill()
            stdout, stderr = proc.communicate()
            return {"is_error": True, "error_message": f"Claude CLI timed out after {timeout}s"}
        duration = time.time() - start

        stdout = (stdout or "").strip()
        stderr = (stderr or "").strip()

        if not stdout:
            return {
                "is_error": True,
                "error_message": stderr or f"Claude CLI returned no output (exit {proc.returncode})",
                "exit_code": proc.returncode,
                "stderr": stderr[:2000],
            }

        try:
            data = json.loads(stdout)
        except json.JSONDecodeError:
            start_idx = stdout.find("{")
            end_idx = stdout.rfind("}")
            if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                try:
                    data = json.loads(stdout[start_idx:end_idx + 1])
                except json.JSONDecodeError:
                    data = None
            else:
                data = None
        if data is None or not isinstance(data, dict):
            return {
                "is_error": True,
                "error_message": "Failed to parse Claude CLI JSON output",
                "raw_stdout": stdout[:5000],
                "stderr": stderr[:2000],
                "exit_code": proc.returncode,
            }

        # Compliance: structured_output is omitted when Claude refuses -> must surface as error
        if data.get("is_error") or ("structured_output" not in data and json_schema):
            refusal = data.get("error_message") or data.get("result") or "Claude refused or returned no structured_output"
            return {
                "is_error": True,
                "error_message": refusal,
                "raw": {k: v for k, v in data.items() if k != "structured_output"},
                "exit_code": proc.returncode,
            }

        data.setdefault("is_error", False)
        data["execution_duration_sec"] = round(duration, 3)
        data["exit_code"] = proc.returncode
        if stderr:
            data["stderr"] = stderr[:2000]
        return data

    except FileNotFoundError:
        return {"is_error": True, "error_message": f"Claude CLI binary '{claude_bin}' not found. Install Claude Code (npm i -g @anthropic-ai/claude-code) and authenticate once."}
    except Exception as e:
        logger.exception("cli call failed")
        return {"is_error": True, "error_message": str(e)}
    finally:
        if proc is not None and proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                proc.kill()