import argparse
import os
import uvicorn


def main():
    parser = argparse.ArgumentParser(prog="claude-gateway", description="Claude CLI API Gateway")
    sub = parser.add_subparsers(dest="command")

    def add_common(p):
        p.add_argument("--host", default=os.getenv("HOST", "0.0.0.0"), help="Bind host (default: 0.0.0.0)")
        p.add_argument("--port", type=int, default=int(os.getenv("PORT", "8000")), help="Bind port (default: 8000)")
        p.add_argument("--workers", type=int, default=int(os.getenv("WORKERS", "1")), help="Uvicorn workers (default: 1)")
        p.add_argument("--log-level", default=os.getenv("LOG_LEVEL", "info").lower(), help="Log level")
        p.add_argument("--reload", action="store_true", help="Auto-reload (dev only)")
        p.add_argument("--timeout", type=int, default=int(os.getenv("CLAUDE_TIMEOUT", "300")), help="Claude CLI timeout seconds")
        p.add_argument("--max-concurrency", type=int, default=int(os.getenv("MAX_CLI_CONCURRENCY", "4")), help="Max parallel CLI calls")
        p.add_argument("--api-key", default=os.getenv("WRAPPER_API_KEY", ""), help="Gateway API key (clients must send it)")
        p.add_argument("--model", default=os.getenv("CLAUDE_MODEL", ""), help="Default Claude model (e.g. sonnet, opus, haiku, or full model id)")
        p.add_argument("--mcp-config", default=os.getenv("CLAUDE_MCP_CONFIG", ""), help="MCP config JSON/path passed to Claude CLI --mcp-config")
        p.add_argument("--tools", default=os.getenv("CLAUDE_TOOLS", ""), help='Claude CLI tools setting (default: "" disabled). Set to "default" to enable or provide tool list.')

    serve = sub.add_parser("serve", help="Start the API server (default)")
    add_common(serve)
    add_common(parser)

    models_cmd = sub.add_parser("models", help="List supported model names/aliases")

    args = parser.parse_args()

    if args.command == "models":
        from .utils import MODEL_ALIASES
        print("Supported model names (API -> Claude CLI):")
        for k, v in MODEL_ALIASES.items():
            print(f"  {k:20s} -> {v or '(CLI default)'}")
        return

    # Apply CLI options to env so the app picks them up
    if args.api_key:
        os.environ["WRAPPER_API_KEY"] = args.api_key
    if args.timeout:
        os.environ["CLAUDE_TIMEOUT"] = str(args.timeout)
    if args.max_concurrency:
        os.environ["MAX_CLI_CONCURRENCY"] = str(args.max_concurrency)
    if args.model:
        os.environ["CLAUDE_MODEL"] = args.model
    if args.mcp_config:
        os.environ["CLAUDE_MCP_CONFIG"] = args.mcp_config
    if args.tools is not None:
        os.environ["CLAUDE_TOOLS"] = args.tools

    host = args.host
    port = args.port
    workers = args.workers
    log_level = args.log_level
    reload = args.reload

    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        workers=workers,
        log_level=log_level,
        reload=reload,
    )


if __name__ == "__main__":
    main()