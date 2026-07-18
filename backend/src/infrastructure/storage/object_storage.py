"""
Object storage abstraction.

Per Clean Architecture, the application layer depends on this interface,
never on `boto3`/S3 directly, so storage can be swapped (or faked in tests)
without touching use case code.
"""

from abc import ABC, abstractmethod


class ObjectStorageClient(ABC):
    """Interface for presigned-URL-based object storage access."""

    @abstractmethod
    def generate_upload_url(self, key: str, content_type: str, expires_in_seconds: int = 900) -> str:
        """Generates a presigned URL the client can PUT the file to directly.

        Args:
            key: The object storage key to reserve for this upload.
            content_type: The MIME type the client must upload with (enforced
                by the presigned URL's signature -- an upload with a
                different Content-Type header will be rejected by the store).
            expires_in_seconds: How long the URL remains valid.

        Returns:
            A presigned upload URL.
        """
        raise NotImplementedError

    @abstractmethod
    def generate_download_url(self, key: str, expires_in_seconds: int = 900) -> str:
        """Generates a presigned URL the client can GET the file from directly.

        Args:
            key: The object storage key to generate a download URL for.
            expires_in_seconds: How long the URL remains valid.

        Returns:
            A presigned download URL.
        """
        raise NotImplementedError

    @abstractmethod
    def object_exists(self, key: str) -> bool:
        """Checks whether an object exists at the given key.

        Used to confirm an upload actually completed before marking an
        Image as UPLOADED, rather than trusting the client's say-so.

        Args:
            key: The object storage key to check.

        Returns:
            True if an object exists at that key.
        """
        raise NotImplementedError

    @abstractmethod
    def delete_object(self, key: str) -> None:
        """Deletes an object, if it exists.

        Args:
            key: The object storage key to delete.
        """
        raise NotImplementedError
