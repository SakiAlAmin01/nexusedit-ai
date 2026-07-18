"""
Response envelope helpers.

Per the Backend Architecture (Error Handling Standards: "structured error
responses", "consistent across the entire application"), every API response
— success or failure — is shaped through these helpers so consumers can rely
on one predictable envelope regardless of endpoint.
"""

from datetime import datetime, timezone
from typing import Any, TypeVar

T = TypeVar("T")


def success_envelope(data: T, *, meta: dict[str, Any] | None = None) -> dict[str, Any]:
    """Wraps successful response data in the standard success envelope.

    Args:
        data: The payload to return to the client.
        meta: Optional metadata (e.g., pagination cursors, request timing).

    Returns:
        A dict of the form:
        {"success": true, "data": ..., "meta": {...}, "timestamp": "..."}
    """
    return {
        "success": True,
        "data": data,
        "meta": meta or {},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def error_envelope(
    *,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
    correlation_id: str | None = None,
) -> dict[str, Any]:
    """Wraps error information in the standard error envelope.

    Args:
        code: Stable, machine-readable error code (see `src.exceptions.base`).
        message: Human-readable, user-safe error message.
        details: Optional structured extra context (e.g. field errors).
        correlation_id: The request's correlation ID, for support/debugging.

    Returns:
        A dict of the form:
        {"success": false, "error": {"code": ..., "message": ..., "details": {...},
        "correlation_id": "..."}, "timestamp": "..."}
    """
    return {
        "success": False,
        "error": {
            "code": code,
            "message": message,
            "details": details or {},
            "correlation_id": correlation_id,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
