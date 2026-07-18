"""
Images API dependencies.
"""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.ai_orchestrator.bootstrap import get_inference_router
from src.core.ai_orchestrator.router import InferenceRouter
from src.infrastructure.db.repositories.image_repository import SqlAlchemyImageRepository
from src.infrastructure.db.repositories.processing_job_repository import (
    SqlAlchemyProcessingJobRepository,
)
from src.infrastructure.db.session import get_db_session
from src.infrastructure.storage.object_storage import ObjectStorageClient
from src.infrastructure.storage.s3_client import S3ObjectStorageClient

_storage_client: ObjectStorageClient | None = None


def get_image_repository(session: AsyncSession = Depends(get_db_session)) -> SqlAlchemyImageRepository:
    """Provides a request-scoped ImageRepository."""
    return SqlAlchemyImageRepository(session)


def get_processing_job_repository(
    session: AsyncSession = Depends(get_db_session),
) -> SqlAlchemyProcessingJobRepository:
    """Provides a request-scoped ProcessingJobRepository."""
    return SqlAlchemyProcessingJobRepository(session)


def get_storage_client() -> ObjectStorageClient:
    """Provides the process-wide object storage client, constructing it on first use.

    A boto3 client is safe to share across requests (it's not
    connection-per-instance the way a DB session is), so this is a
    singleton rather than request-scoped, matching `get_engine()`'s pattern
    in `infrastructure/db/session.py`.
    """
    global _storage_client
    if _storage_client is None:
        _storage_client = S3ObjectStorageClient()
    return _storage_client


def get_ai_router() -> InferenceRouter:
    """Provides the process-wide InferenceRouter."""
    return get_inference_router()
