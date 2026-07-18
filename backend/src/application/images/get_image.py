"""
Use cases: read-side operations for images (get, list, download URL).
"""

import uuid

from src.application.images.dto import DownloadUrlOutput, ImageOutput
from src.domain.imaging.entities import Image, ProcessingJob
from src.domain.imaging.exceptions import ImageNotFoundError, ImageNotOwnedError, ResultNotAvailableError
from src.domain.imaging.repositories import ImageRepository, ProcessingJobRepository
from src.domain.imaging.value_objects import JobStatus
from src.infrastructure.storage.object_storage import ObjectStorageClient

_DOWNLOAD_URL_EXPIRY_SECONDS = 900


def _to_output(image: Image, latest_job: ProcessingJob | None) -> ImageOutput:
    return ImageOutput(
        id=image.id,
        original_filename=image.original_filename,
        content_type=image.content_type,
        size_bytes=image.size_bytes,
        status=image.status.value,
        created_at=image.created_at,
        latest_job_status=latest_job.status.value if latest_job else None,
        latest_job_error=latest_job.error_message if latest_job else None,
        latest_job_confidence=latest_job.confidence if latest_job else None,
    )


async def _get_owned_image(
    image_repository: ImageRepository, owner_id: uuid.UUID, image_id: uuid.UUID
) -> Image:
    """Shared ownership-enforcing fetch used by all three use cases below."""
    image = await image_repository.get_by_id(image_id)
    if image is None:
        raise ImageNotFoundError()
    if image.owner_id != owner_id:
        raise ImageNotOwnedError()
    return image


class GetImageUseCase:
    """Fetches a single image and its most recent processing job's status."""

    def __init__(self, image_repository: ImageRepository, job_repository: ProcessingJobRepository) -> None:
        self._image_repository = image_repository
        self._job_repository = job_repository

    async def execute(self, owner_id: uuid.UUID, image_id: uuid.UUID) -> ImageOutput:
        """Returns the image's details, including its latest job's status if any.

        Raises:
            ImageNotFoundError: If no such image exists.
            ImageNotOwnedError: If the image belongs to a different user.
        """
        image = await _get_owned_image(self._image_repository, owner_id, image_id)
        latest_job = await self._job_repository.get_latest_for_image(image_id)
        return _to_output(image, latest_job)


class ListImagesUseCase:
    """Lists a user's uploaded images, most recent first, paginated."""

    def __init__(self, image_repository: ImageRepository, job_repository: ProcessingJobRepository) -> None:
        self._image_repository = image_repository
        self._job_repository = job_repository

    async def execute(self, owner_id: uuid.UUID, *, limit: int = 50, offset: int = 0) -> list[ImageOutput]:
        """Returns a page of the caller's images with their latest job status."""
        images = await self._image_repository.list_for_owner(owner_id, limit=limit, offset=offset)
        outputs = []
        for image in images:
            latest_job = await self._job_repository.get_latest_for_image(image.id)
            outputs.append(_to_output(image, latest_job))
        return outputs


class GetDownloadUrlUseCase:
    """Issues a presigned download URL for an image's original or processed result."""

    def __init__(
        self,
        image_repository: ImageRepository,
        job_repository: ProcessingJobRepository,
        storage_client: ObjectStorageClient,
    ) -> None:
        self._image_repository = image_repository
        self._job_repository = job_repository
        self._storage_client = storage_client

    async def execute(
        self, owner_id: uuid.UUID, image_id: uuid.UUID, *, variant: str = "original"
    ) -> DownloadUrlOutput:
        """Returns a presigned download URL for the requested variant.

        Args:
            owner_id: The caller's user ID, for ownership enforcement.
            image_id: The image to download.
            variant: Either "original" (the uploaded file) or "processed"
                (the most recent successful job's result).

        Raises:
            ImageNotFoundError: If no such image exists.
            ImageNotOwnedError: If the image belongs to a different user.
            ResultNotAvailableError: If `variant="processed"` but no job has succeeded yet.
            ValueError: If `variant` isn't "original" or "processed".
        """
        image = await _get_owned_image(self._image_repository, owner_id, image_id)

        if variant == "original":
            key = image.storage_key
        elif variant == "processed":
            latest_job = await self._job_repository.get_latest_for_image(image_id)
            if latest_job is None or latest_job.status != JobStatus.SUCCEEDED or not latest_job.result_storage_key:
                raise ResultNotAvailableError()
            key = latest_job.result_storage_key
        else:
            raise ValueError(f"Unknown variant '{variant}'; expected 'original' or 'processed'.")

        url = self._storage_client.generate_download_url(key, expires_in_seconds=_DOWNLOAD_URL_EXPIRY_SECONDS)
        return DownloadUrlOutput(download_url=url, expires_in_seconds=_DOWNLOAD_URL_EXPIRY_SECONDS)
