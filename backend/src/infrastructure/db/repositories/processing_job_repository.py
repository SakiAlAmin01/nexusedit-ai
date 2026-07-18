"""
SQLAlchemy-backed ProcessingJobRepository implementation.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.imaging.entities import ProcessingJob
from src.domain.imaging.repositories import ProcessingJobRepository
from src.domain.imaging.value_objects import JobStatus
from src.models.imaging import ProcessingJobModel


def _to_entity(row: ProcessingJobModel) -> ProcessingJob:
    return ProcessingJob(
        id=row.id,
        image_id=row.image_id,
        task_type=row.task_type,
        status=JobStatus(row.status),
        model_used=row.model_used,
        confidence=row.confidence,
        result_storage_key=row.result_storage_key,
        error_message=row.error_message,
        created_at=row.created_at,
        completed_at=row.completed_at,
    )


def _to_row(job: ProcessingJob) -> ProcessingJobModel:
    return ProcessingJobModel(
        id=job.id,
        image_id=job.image_id,
        task_type=job.task_type,
        status=job.status.value,
        model_used=job.model_used,
        confidence=job.confidence,
        result_storage_key=job.result_storage_key,
        error_message=job.error_message,
        created_at=job.created_at,
        completed_at=job.completed_at,
    )


class SqlAlchemyProcessingJobRepository(ProcessingJobRepository):
    """Persists `ProcessingJob` entities via an async SQLAlchemy session."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, job_id: uuid.UUID) -> ProcessingJob | None:
        row = await self._session.get(ProcessingJobModel, job_id)
        return _to_entity(row) if row else None

    async def add(self, job: ProcessingJob) -> None:
        self._session.add(_to_row(job))
        await self._session.flush()

    async def update(self, job: ProcessingJob) -> None:
        row = await self._session.get(ProcessingJobModel, job.id)
        if row is None:
            raise ValueError(f"Cannot update non-existent job {job.id}")
        row.status = job.status.value
        row.model_used = job.model_used
        row.confidence = job.confidence
        row.result_storage_key = job.result_storage_key
        row.error_message = job.error_message
        row.completed_at = job.completed_at
        await self._session.flush()

    async def get_latest_for_image(self, image_id: uuid.UUID) -> ProcessingJob | None:
        result = await self._session.execute(
            select(ProcessingJobModel)
            .where(ProcessingJobModel.image_id == image_id)
            .order_by(ProcessingJobModel.created_at.desc())
            .limit(1)
        )
        row = result.scalar_one_or_none()
        return _to_entity(row) if row else None
