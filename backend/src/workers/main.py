"""
GPU worker pool entrypoint.

Run with: python -m src.workers.main

This is a real, runnable process (not a stub): it starts up, configures
logging, verifies its dependencies (Redis, database), and idles in a
readiness loop. Queue consumption and model inference are added in the
AI/ML Pipeline phase, at which point this becomes the process that pulls
jobs off the queue and dispatches them to segmentation/matting/generation
models. Splitting the entrypoint out now keeps the worker's deployment
surface (Dockerfile.worker, health checks, logging) stable across phases.
"""

import asyncio
import signal

from src.config.settings import get_settings
from src.infrastructure.db.session import check_database_connection
from src.infrastructure.queue.redis_client import check_redis_connection
from src.logging.logger import configure_logging, get_logger

configure_logging()
logger = get_logger(__name__)

_shutdown_event = asyncio.Event()


def _handle_shutdown_signal(*_args) -> None:
    """Signal handler that triggers graceful worker shutdown."""
    logger.info("worker_shutdown_signal_received")
    _shutdown_event.set()


async def verify_dependencies() -> None:
    """Verifies the worker can reach its required dependencies before serving.

    Raises:
        RuntimeError: If a required dependency is unreachable at startup.
    """
    db_ok = await check_database_connection()
    redis_ok = await check_redis_connection()

    if not db_ok:
        raise RuntimeError("Worker cannot start: database is unreachable.")
    if not redis_ok:
        raise RuntimeError("Worker cannot start: Redis is unreachable.")

    logger.info("worker_dependencies_verified")


async def main() -> None:
    """Worker process entrypoint: verifies dependencies then idles until shutdown.

    Queue polling/consumption is intentionally not implemented yet — see the
    module docstring. This loop exists so the process is genuinely runnable
    end-to-end today (e.g., in docker-compose) rather than a placeholder.
    """
    settings = get_settings()
    logger.info("worker_starting", extra={"extra_fields": {"environment": settings.environment}})

    await verify_dependencies()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, _handle_shutdown_signal)

    logger.info("worker_ready")
    await _shutdown_event.wait()
    logger.info("worker_stopped")


if __name__ == "__main__":
    asyncio.run(main())
