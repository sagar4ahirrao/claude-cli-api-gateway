import argparse
import os
import uvicorn


def main():
    parser = argparse.ArgumentParser(prog="claude-api-wrapper", description="Claude CLI API Gateway")
    sub = parser.add_subparsers(dest="command")

    serve = sub.add_parser("serve", help="Start the API server (default)")
    serve.add_argument("--host", default=os.getenv("HOST", "0.0.0.0"))
    serve.add_argument("--port", type=int, default=int(os.getenv("PORT", "8000")))
    serve.add_argument("--workers", type=int, default=int(os.getenv("WORKERS", "1")))
    serve.add_argument("--log-level", default=os.getenv("LOG_LEVEL", "info").lower())

    # also accept top-level flags for convenience: `claude-api-wrapper --port 8000`
    parser.add_argument("--host", default=os.getenv("HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.getenv("PORT", "8000")))
    parser.add_argument("--workers", type=int, default=int(os.getenv("WORKERS", "1")))
    parser.add_argument("--log-level", default=os.getenv("LOG_LEVEL", "info").lower())

    args = parser.parse_args()

    # default to serve
    host = args.host
    port = args.port
    workers = args.workers
    log_level = args.log_level

    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        workers=workers,
        log_level=log_level,
    )


if __name__ == "__main__":
    main()