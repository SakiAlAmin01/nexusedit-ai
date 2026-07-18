"""
Global exception handling.

Per the Backend Architecture ("centralized error handling", "never allow
silent failures"), every exception — whether a known domain error or an
unhandled bug — passes through here exactly once and is turned into a
structured, envelope-shaped HTTP response with an appropriate status code.
Unexpected errors are logged with full detail server-side but never leak
internals (stack traces, SQL, file paths) to the client.
"""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from src.exceptions.base import NexusEditError
from src.logging.logger import get_logger
from src.utilities.response_envelope import error_envelope

logger = get_logger(__name__)


def register_exception_handlers(app: FastAPI) -> None:
    """Registers all global exception handlers on the FastAPI application.

    Args:
        app: The FastAPI application instance to attach handlers to.
    """

    @app.exception_handler(NexusEditError)
    async def handle_domain_error(request: Request, exc: NexusEditError) -> JSONResponse:
        """Handles known, expected domain/application errors.

        Args:
            request: The request during which the error occurred.
            exc: The raised domain error.

        Returns:
            A JSON response shaped by the standard error envelope.
        """
        correlation_id = getattr(request.state, "correlation_id", None)
        logger.warning(
            "domain_error",
            extra={
                "extra_fields": {
                    "code": exc.code,
                    "path": request.url.path,
                    "correlation_id": correlation_id,
                }
            },
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=error_envelope(
                code=exc.code,
                message=exc.message,
                details=exc.details,
                correlation_id=correlation_id,
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        """Handles Pydantic/FastAPI request schema validation failures.

        Args:
            request: The request that failed validation.
            exc: The validation error raised by FastAPI.

        Returns:
            A 422 JSON response shaped by the standard error envelope.
        """
        correlation_id = getattr(request.state, "correlation_id", None)
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=error_envelope(
                code="REQUEST_VALIDATION_ERROR",
                message="The request payload failed validation.",
                details={"errors": exc.errors()},
                correlation_id=correlation_id,
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        """Handles any exception not covered by a more specific handler.

        Logs full exception details server-side for diagnosis, while returning
        a generic, safe message to the client to avoid leaking internals.

        Args:
            request: The request during which the error occurred.
            exc: The unexpected exception.

        Returns:
            A 500 JSON response shaped by the standard error envelope.
        """
        correlation_id = getattr(request.state, "correlation_id", None)
        logger.exception(
            "unhandled_error",
            extra={
                "extra_fields": {
                    "path": request.url.path,
                    "correlation_id": correlation_id,
                }
            },
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_envelope(
                code="INTERNAL_ERROR",
                message="An unexpected error occurred. Our team has been notified.",
                correlation_id=correlation_id,
            ),
        )
