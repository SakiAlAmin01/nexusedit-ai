"""
Structured logging configuration.

Per the System Architecture Blueprint (Backend Architecture → Logging), all
application logs are emitted as structured JSON events carrying a correlation
ID, so they can be aggregated and traced across the stateless web tier and the
GPU worker pool in a centralized log system (e.g., CloudWatch, ELK, Loki).
"""

import logging
import sys
from contextvars import ContextVar
from typing import Any

from pythonjsonlogger.json import JsonFormatter

from src.config.settings import get_settings

# Correlation ID for the current request/task, set by CorrelationIdMiddleware
# and read by the logging filter below so every log line within a request can
# be tied back to that request without threading the ID through every call.
correlation_id_ctx: ContextVar[str] = ContextVar("correlation_id", default="-")


class CorrelationIdFilter(logging.Filter):
    """Injects the current request's correlation ID into every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Attaches the correlation_id attribute to the log record.

        Args:
            record: The log record being emitted.

        Returns:
            Always True; this filter enriches records rather than dropping them.
        """
        record.correlation_id = correlation_id_ctx.get()
        return True


def configure_logging() -> None:
    """Configures the root logger for structured JSON output.

    Idempotent: safe to call multiple times (e.g., once in the ASGI app and
    once in each worker entrypoint) without duplicating handlers.
    """
    settings = get_settings()
    root_logger = logging.getLogger()

    if any(isinstance(h, logging.StreamHandler) for h in root_logger.handlers):
        return

    handler = logging.StreamHandler(stream=sys.stdout)
    formatter = JsonFormatter(
        fmt="%(asctime)s %(levelname)s %(name)s %(correlation_id)s %(message)s",
        rename_fields={"asctime": "timestamp", "levelname": "level", "name": "logger"},
    )
    handler.setFormatter(formatter)
    handler.addFilter(CorrelationIdFilter())

    root_logger.handlers = [handler]
    root_logger.setLevel(settings.log_level)


def get_logger(name: str) -> logging.Logger:
    """Returns a module-scoped logger that emits structured, correlated JSON.

    Args:
        name: Logger name, conventionally `__name__` of the calling module.

    Returns:
        A configured logging.Logger instance.
    """
    return logging.getLogger(name)


def log_context(**fields: Any) -> dict[str, Any]:
    """Builds a structured `extra` dict for attaching ad-hoc fields to a log call.

    Example:
        logger.info("image processed", extra=log_context(image_id=image_id, duration_ms=42))

    Args:
        **fields: Arbitrary key/value pairs to attach to the log record.

    Returns:
        A dict suitable for passing as the `extra` argument to a logging call.
    """
    return {"extra_fields": fields}
