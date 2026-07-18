"""
Correlation ID middleware.

Assigns (or propagates) a unique request identifier to every inbound HTTP
request, stores it in a context variable for structured logging, and echoes
it back in the response headers so clients and downstream services (queue
consumers, GPU workers) can correlate a single logical operation across the
whole system.
"""

import uuid

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from src.config.settings import get_settings
from src.logging.logger import correlation_id_ctx


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """Ensures every request carries a correlation ID, generating one if absent."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Attaches a correlation ID to the request context and response headers.

        Args:
            request: The incoming Starlette/FastAPI request.
            call_next: The next handler in the middleware chain.

        Returns:
            The response, with the correlation ID header set.
        """
        settings = get_settings()
        header_name = settings.request_id_header

        correlation_id = request.headers.get(header_name) or str(uuid.uuid4())
        token = correlation_id_ctx.set(correlation_id)
        request.state.correlation_id = correlation_id

        try:
            response = await call_next(request)
        finally:
            correlation_id_ctx.reset(token)

        response.headers[header_name] = correlation_id
        return response
