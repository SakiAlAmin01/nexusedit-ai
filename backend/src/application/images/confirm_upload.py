"""
Use case: confirm an upload completed successfully.
"""

import uuid

from src.domain.imaging.exceptions import ImageNotFoundError, ImageNotOwnedError
from src.domain.imaging.repositories import ImageRepository
from src.exceptions.base import ValidationError
from src.infrastructure.storage.object_storage import ObjectStorageClient


class ConfirmUploadUseCase:
    """Verifies an upload actually landed in object storage and marks it UPLOADED.

    Never trusts the client's say-so that an upload succeeded -- confirms
    via `ObjectStorageClient.object_exists` first, so a subsequent
    `ProcessImageUseCase` call can rely on the file genuinely being present.
    """

    def __init__(self, image_repository: ImageRepository, storage_client: ObjectStorageClient) -> None:
        self._image_repository = image_repository
        self._storage_client = storage_client

    async def execute(self, owner_id: uuid.UUID, image_id: uuid.UUID) -> None:
        """Confirms the upload and updates the image's status.

        Args:
            owner_id: The caller's user ID, for ownership enforcement.
            image_id: The image to confirm.

        Raises:
            ImageNotFoundError: If no such image exists.
            ImageNotOwnedError: If the image belongs to a different user.
            ValidationError: If no object exists yet at the image's storage key.
        """
        image = await self._image_repository.get_by_id(image_id)
        if image is None:
            raise ImageNotFoundError()
        if image.owner_id != owner_id:
            raise ImageNotOwnedError()

        if not self._storage_client.object_exists(image.storage_key):
            raise ValidationError(
                "The file hasn't finished uploading yet. Please retry once the upload completes."
            )

        image.mark_uploaded()
        await self._image_repository.update(image)
