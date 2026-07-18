"""
Imaging repository interfaces.
"""

import uuid
from abc import ABC, abstractmethod

from src.domain.imaging.entities import Image, ProcessingJob


class ImageRepository(ABC):
    """Persistence interface for `Image` entities."""

    @abstractmethod
    async def get_by_id(self, image_id: uuid.UUID) -> Image | None:
        """Fetches an image by ID."""
        raise NotImplementedError

    @abstractmethod
    async def add(self, image: Image) -> None:
        """Persists a new image record."""
        raise NotImplementedError

    @abstractmethod
    async def update(self, image: Image) -> None:
        """Persists changes to an existing image record."""
        raise NotImplementedError

    @abstractmethod
    async def list_for_owner(
        self, owner_id: uuid.UUID, *, limit: int = 50, offset: int = 0
    ) -> list[Image]:
        """Lists images owned by a user, most recent first.

        Args:
            owner_id: The owning user's ID.
            limit: Maximum number of results.
            offset: Number of results to skip, for pagination.

        Returns:
            A list of Image entities, newest first.
        """
        raise NotImplementedError


class ProcessingJobRepository(ABC):
    """Persistence interface for `ProcessingJob` entities."""

    @abstractmethod
    async def get_by_id(self, job_id: uuid.UUID) -> ProcessingJob | None:
        """Fetches a job by ID."""
        raise NotImplementedError

    @abstractmethod
    async def add(self, job: ProcessingJob) -> None:
        """Persists a new job record."""
        raise NotImplementedError

    @abstractmethod
    async def update(self, job: ProcessingJob) -> None:
        """Persists changes to an existing job record."""
        raise NotImplementedError

    @abstractmethod
    async def get_latest_for_image(self, image_id: uuid.UUID) -> ProcessingJob | None:
        """Fetches the most recently created job for an image, if any."""
        raise NotImplementedError
