import asyncio
import os
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Any

# Bound the number of concurrent CLI processes to avoid fork-bomb / memory exhaustion
MAX_CLI_CONCURRENCY = int(os.getenv("MAX_CLI_CONCURRENCY", "4"))

_executor: ThreadPoolExecutor | None = None
_semaphore: asyncio.Semaphore | None = None


def get_executor() -> ThreadPoolExecutor:
    global _executor
    if _executor is None:
        _executor = ThreadPoolExecutor(max_workers=MAX_CLI_CONCURRENCY, thread_name_prefix="claude-cli")
    return _executor


def get_semaphore() -> asyncio.Semaphore:
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(MAX_CLI_CONCURRENCY)
    return _semaphore


async def run_cli_async(func: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """Run a blocking CLI call in the threadpool with concurrency limiting."""
    sem = get_semaphore()
    async with sem:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(get_executor(), lambda: func(*args, **kwargs))