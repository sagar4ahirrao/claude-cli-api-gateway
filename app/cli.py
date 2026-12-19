import os
import uvicorn


def main():
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    workers = int(os.getenv("WORKERS", "1"))  # keep 1: CLI calls are process-spawned & concurrency-limited in-app
    uvicorn.run("app.main:app", host=host, port=port, workers=workers, log_level=os.getenv("LOG_LEVEL", "info").lower())


if __name__ == "__main__":
    main()