"""
Use case: request a presigned upload URL for a new image.
"""

import uuid

from src.application.images.dto import RequestUploadUrlInput, RequestUploadUrlOutput
from src.domain.imaging.entities import Image
from src.domain.imaging.exceptions import FileTooLargeError, UnsupportedContentTypeError
from src.domain.imaging.repositories import ImageRepository
from src.domain.imaging.value_objects import validate_content_type, validate_size
from src.infrastructure.storage.object_storage import ObjectStorageClient

_UPLOAD_URL_EXPIRY_SECONDS = 900


class RequestUploadUrlUseCase:
    """Creates a pending image record and issues a presigned upload URL.

    The actual file bytes never pass through the API server -- the client
    uploads directly to object storage using the returned URL, then calls
    `ConfirmUploadUseCase` once the upload succeeds.
    """

    def __init__(self, image_repository: ImageRepository, storage_client: ObjectStorageClient) -> None:
        self._image_repository = image_repository
        self._storage_client = storage_client

    async def execute(self, data: RequestUploadUrlInput) -> RequestUploadUrlOutput:
        """Validates the upload request and issues a presigned URL.

        Args:
            data: The requested upload's metadata.

        Returns:
            The new image's ID, a presigned upload URL, and its expiry.

        Raises:
            UnsupportedContentTypeError: If the content type isn't a supported image format.
            FileTooLargeError: If the declared size exceeds the platform limit.
        """
        try:
            validate_content_type(data.content_type)
            validate_size(data.size_bytes)
        except ValueError as exc:
            message = str(exc)
            if "content type" in message.lower():
                raise UnsupportedContentTypeError(message) from exc
            raise FileTooLargeError(message) from exc

        image_id = uuid.uuid4()
        storage_key = f"uploads/{data.owner_id}/{image_id}"

        image = Image(
            id=image_id,
            owner_id=data.owner_id,
            original_filename=data.filename,
            content_type=data.content_type,
            size_bytes=data.size_bytes,
            storage_key=storage_key,
        )
        await self._image_repository.add(image)

        upload_url = self._storage_client.generate_upload_url(
            storage_key, data.content_type, expires_in_seconds=_UPLOAD_URL_EXPIRY_SECONDS
        )

        return RequestUploadUrlOutput(
            image_id=image_id,
            upload_url=upload_url,
            storage_key=storage_key,
            expires_in_seconds=_UPLOAD_URL_EXPIRY_SECONDS,
        )
