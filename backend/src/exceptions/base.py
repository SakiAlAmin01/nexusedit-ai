"""
Domain-specific exception hierarchy.

Per the System Architecture Blueprint (Backend Architecture → Exceptions),
every exception raised by domain/application code is a subclass of
`NexusEditError` carrying a stable machine-readable `code`, an HTTP status,
and a safe, user-facing `message`. Infrastructure details never leak into
`message`. These are translated into structured HTTP responses by the global
exception handler registered in `src.middleware.error_handler`.
"""

from http import HTTPStatus


class NexusEditError(Exception):
    """Base class for all application-raised (as opposed to unexpected) errors.

    Attributes:
        code: Stable, machine-readable error code (e.g. "IMAGE_NOT_FOUND"),
            safe to expose to API consumers and used by client SDKs to branch
            on error type without parsing human-readable text.
        message: Human-readable, user-safe explanation of what went wrong.
        status_code: HTTP status code this error maps to.
        details: Optional structured extra context (e.g. field-level
            validation errors), safe for client consumption.
    """

    code: str = "INTERNAL_ERROR"
    status_code: int = HTTPStatus.INTERNAL_SERVER_ERROR

    def __init__(self, message: str, *, details: dict | None = None) -> None:
        """Initializes the error.

        Args:
            message: Human-readable, user-safe explanation of the failure.
            details: Optional structured extra context safe for API consumers.
        """
        super().__init__(message)
        self.message = message
        self.details = details or {}


class NotFoundError(NexusEditError):
    """Raised when a requested resource does not exist or is not visible to the caller."""

    code = "NOT_FOUND"
    status_code = HTTPStatus.NOT_FOUND


class ValidationError(NexusEditError):
    """Raised when input fails a domain-level validation rule (beyond schema validation)."""

    code = "VALIDATION_ERROR"
    status_code = HTTPStatus.UNPROCESSABLE_ENTITY


class UnauthorizedError(NexusEditError):
    """Raised when a request lacks valid authentication credentials."""

    code = "UNAUTHORIZED"
    status_code = HTTPStatus.UNAUTHORIZED


class ForbiddenError(NexusEditError):
    """Raised when an authenticated principal lacks permission for the action."""

    code = "FORBIDDEN"
    status_code = HTTPStatus.FORBIDDEN


class ConflictError(NexusEditError):
    """Raised when a request conflicts with the current state of a resource."""

    code = "CONFLICT"
    status_code = HTTPStatus.CONFLICT


class RateLimitExceededError(NexusEditError):
    """Raised when a caller has exceeded their allotted request rate or usage quota."""

    code = "RATE_LIMIT_EXCEEDED"
    status_code = HTTPStatus.TOO_MANY_REQUESTS


class DependencyUnavailableError(NexusEditError):
    """Raised when a required downstream dependency (DB, queue, storage, AI provider) is unavailable."""

    code = "DEPENDENCY_UNAVAILABLE"
    status_code = HTTPStatus.SERVICE_UNAVAILABLE
