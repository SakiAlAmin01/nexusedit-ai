"""
ASGI application entrypoint.

Run locally with:
    uvicorn main:app --reload --host 0.0.0.0 --port 8000

This module's only responsibility is composition: it wires together
configuration, logging, middleware, exception handlers, and routers. It
contains no business logic, per Clean Architecture's separation of the
presentation/composition layer from domain and application logic.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from src.api.v1.router import api_router
from src.config.settings import get_settings
from src.core.ai_orchestrator.bootstrap import get_inference_router
from src.logging.logger import configure_logging, get_logger
from src.middleware.correlation_id import CorrelationIdMiddleware
from src.middleware.error_handler import register_exception_handlers

settings = get_settings()
configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manages application startup and shutdown events.

    Args:
        app: The FastAPI application instance.

    Yields:
        Control back to FastAPI while the application is running.
    """
    logger.info("service_starting", extra={"extra_fields": {"environment": settings.environment}})
    get_inference_router()  # loads config/ai_models.yaml; fails fast on misconfiguration
    yield
    logger.info("service_stopping")


def create_app() -> FastAPI:
    """Application factory: builds and configures the FastAPI instance.

    Using a factory (rather than a bare module-level `app`) keeps test setup
    clean — tests can construct isolated app instances with overridden
    dependencies rather than sharing global state.

    Returns:
        A fully configured FastAPI application instance.
    """
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(CorrelationIdMiddleware)

    register_exception_handlers(app)

    app.include_router(api_router, prefix=settings.api_v1_prefix)

    # Exposes request count, latency histograms, and in-progress requests at
    # /metrics in Prometheus text format, per the Monitoring standard.
    Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)

    return app


app = create_app()
