"""
Local filesystem object storage client.

Per Prompt 06 Part 3 (3.5, "Storage Abstraction"): the codebase must
support swapping between Local, S3, or GCS. `S3ObjectStorageClient`
already covers S3/MinIO; this covers Local. A GCS implementation would
follow the identical pattern (implement `ObjectStorageClient`, add a
`google-cloud-storage`-based adapter) once actually needed -- not built
speculatively here since nothing in the current stack requires it yet.

Unlike `S3ObjectStorageClient`, this one is genuinely executable in this
sandbox (no network egress required) since it's just filesystem I/O.
"""

import shutil
from pathlib import Path

from src.infrastructure.storage.object_storage import ObjectStorageClient


class LocalObjectStorageClient(ObjectStorageClient):
    """ObjectStorageClient implementation backed by the local filesystem.

    Intended for local development/testing without running MinIO, and for
    dataset-lifecycle tooling (sanitization, annotation) that often runs
    against a local working copy before anything is uploaded to S3/MinIO.
    "Presigned URLs" are simply `file://` paths here -- there's no
    authentication boundary to cross for local files, so the URL/path
    distinction that matters for S3 doesn't apply.
    """

    def __init__(self, base_path: str) -> None:
        """Initializes the client.

        Args:
            base_path: Root directory under which all keys are stored.
                Created if it doesn't already exist.
        """
        self._base_path = Path(base_path)
        self._base_path.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        """Resolves a storage key to an absolute local path, rejecting path traversal.

        Args:
            key: The storage key to resolve.

        Returns:
            The resolved absolute path.

        Raises:
            ValueError: If the resolved path would escape `base_path` (path traversal).
        """
        resolved = (self._base_path / key).resolve()
        if not str(resolved).startswith(str(self._base_path.resolve())):
            raise ValueError(f"Storage key '{key}' resolves outside the storage root.")
        return resolved

    def generate_upload_url(self, key: str, content_type: str, expires_in_seconds: int = 900) -> str:
        path = self._resolve(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        return f"file://{path}"

    def generate_download_url(self, key: str, expires_in_seconds: int = 900) -> str:
        return f"file://{self._resolve(key)}"

    def object_exists(self, key: str) -> bool:
        return self._resolve(key).is_file()

    def delete_object(self, key: str) -> None:
        path = self._resolve(key)
        if path.is_file():
            path.unlink()

    def write_bytes(self, key: str, data: bytes) -> None:
        """Local-only convenience method: writes bytes directly to a key.

        Not part of `ObjectStorageClient`'s interface (S3 doesn't offer a
        synchronous "write bytes as this API call" primitive the same way --
        real S3 uploads go through the presigned URL) but useful for local
        dataset-lifecycle tooling and tests that need to seed files.
        """
        path = self._resolve(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def copy_from_local_path(self, key: str, source_path: str) -> None:
        """Local-only convenience method: copies an existing local file into storage."""
        destination = self._resolve(key)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(source_path, destination)
