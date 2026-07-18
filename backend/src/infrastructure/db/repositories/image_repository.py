"""
SQLAlchemy-backed ImageRepository implementation.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.imaging.entities import Image
from src.domain.imaging.repositories import ImageRepository
from src.domain.imaging.value_objects import ImageStatus
from src.models.imaging import ImageModel


def _to_entity(row: ImageModel) -> Image:
    return Image(
        id=row.id,
        owner_id=row.owner_id,
        original_filename=row.original_filename,
        content_type=row.content_type,
        size_bytes=row.size_bytes,
        storage_key=row.storage_key,
        status=ImageStatus(row.status),
        created_at=row.created_at,
    )


def _to_row(image: Image) -> ImageModel:
    return ImageModel(
        id=image.id,
        owner_id=image.owner_id,
        original_filename=image.original_filename,
        content_type=image.content_type,
        size_bytes=image.size_bytes,
        storage_key=image.storage_key,
        status=image.status.value,
        created_at=image.created_at,
    )


class SqlAlchemyImageRepository(ImageRepository):
    """Persists `Image` entities via an async SQLAlchemy session."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, image_id: uuid.UUID) -> Image | None:
        row = await self._session.get(ImageModel, image_id)
        return _to_entity(row) if row else None

    async def add(self, image: Image) -> None:
        self._session.add(_to_row(image))
        await self._session.flush()

    async def update(self, image: Image) -> None:
        row = await self._session.get(ImageModel, image.id)
        if row is None:
            raise ValueError(f"Cannot update non-existent image {image.id}")
        row.status = image.status.value
        await self._session.flush()

    async def list_for_owner(
        self, owner_id: uuid.UUID, *, limit: int = 50, offset: int = 0
    ) -> list[Image]:
        result = await self._session.execute(
            select(ImageModel)
            .where(ImageModel.owner_id == owner_id)
            .order_by(ImageModel.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return [_to_entity(row) for row in result.scalars().all()]
