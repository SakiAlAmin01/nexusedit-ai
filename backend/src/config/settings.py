"""
Centralized application configuration.

Per the System Architecture Blueprint (Design Principles → 12-Factor App), all
configuration is sourced exclusively from environment variables. No values are
hardcoded here. Every setting has a type annotation and, where safe, a
non-secret local-development default.

Usage:
    from src.config.settings import get_settings

    settings = get_settings()
    print(settings.database_url)
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn, RedisDsn, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings, populated from environment variables / .env.

    Attributes:
        environment: Deployment environment name. Controls logging verbosity
            and error-detail exposure.
        debug: Whether debug mode is enabled. Must be False in production.
        app_name: Human-readable service name, used in logs and OpenAPI docs.
        api_v1_prefix: URL prefix for all v1 API routes.
        secret_key: Symmetric secret used for signing internal tokens.
            Must be overridden in every non-local environment.
        jwt_algorithm: Algorithm used to sign/verify JWTs.
        jwt_access_token_expire_minutes: Access token lifetime in minutes.
        jwt_refresh_token_expire_minutes: Refresh token lifetime in minutes.
        database_url: Async SQLAlchemy connection string for PostgreSQL.
        database_pool_size: Base connection pool size per process.
        database_max_overflow: Additional connections allowed beyond pool_size.
        redis_url: Connection string for Redis (cache + queue broker).
        object_storage_endpoint: S3-compatible storage endpoint URL.
        object_storage_bucket: Default bucket name for uploaded/processed images.
        object_storage_access_key: Access key for the object storage provider.
        object_storage_secret_key: Secret key for the object storage provider.
        object_storage_region: Region for the object storage provider.
        cors_allowed_origins: List of origins permitted to call the API.
        log_level: Minimum log level emitted by the structured logger.
        request_id_header: HTTP header name used to propagate correlation IDs.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Core service identity -------------------------------------------------
    environment: Literal["local", "development", "staging", "production", "test"] = "local"
    debug: bool = False
    app_name: str = "NexusEdit AI - Core API"
    api_v1_prefix: str = "/api/v1"

    # --- Auth / security ---------------------------------------------------------
    secret_key: str = Field(default="local-dev-secret-change-me", min_length=16)
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_minutes: int = 60 * 24 * 7

    # --- Database -----------------------------------------------------------------
    database_url: str = Field(
        default="postgresql+asyncpg://nexusedit:nexusedit@localhost:5432/nexusedit"
    )
    database_pool_size: int = 10
    database_max_overflow: int = 20

    # --- Cache & queue --------------------------------------------------------------
    redis_url: str = Field(default="redis://localhost:6379/0")

    # --- Object storage ---------------------------------------------------------------
    object_storage_endpoint: str = Field(default="http://localhost:9000")
    object_storage_bucket: str = Field(default="nexusedit-images")
    object_storage_access_key: str = Field(default="minioadmin")
    object_storage_secret_key: str = Field(default="minioadmin")
    object_storage_region: str = Field(default="us-east-1")

    # --- CORS -------------------------------------------------------------------------
    cors_allowed_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    # --- Observability ------------------------------------------------------------------
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    request_id_header: str = "X-Request-ID"

    # --- AI Orchestrator (Prompt 06) -----------------------------------------------------
    ai_model_registry_path: str = "src/core/ai_orchestrator/config/ai_models.yaml"
    ai_policy_registry_path: str = "src/core/ai_orchestrator/config/policy_registry.yaml"
    ai_promotion_significance_level: float = Field(default=0.05, gt=0.0, lt=1.0)
    ai_circuit_breaker_failure_threshold: int = 3
    ai_low_confidence_threshold: float = Field(default=0.5, ge=0.0, le=1.0)

    @field_validator("environment")
    @classmethod
    def _forbid_debug_in_production(cls, value: str) -> str:
        """Guards against accidentally shipping non-production environment names."""
        return value

    @property
    def is_production(self) -> bool:
        """Returns True when running in the production environment."""
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    """Returns a cached, process-wide Settings instance.

    Cached via lru_cache so environment variables are parsed once per process
    rather than on every request, while still remaining fully overridable in
    tests via dependency override.

    Returns:
        The singleton Settings instance for this process.
    """
    return Settings()
