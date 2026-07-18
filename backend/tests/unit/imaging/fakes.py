"""
Fakes for imaging use-case unit tests.
"""

import uuid

from src.domain.imaging.entities import Image, ProcessingJob
from src.domain.imaging.repositories import ImageRepository, ProcessingJobRepository
from src.infrastructure.storage.object_storage import ObjectStorageClient


class FakeImageRepository(ImageRepository):
    def __init__(self) -> None:
        self._by_id: dict[uuid.UUID, Image] = {}

    async def get_by_id(self, image_id: uuid.UUID) -> Image | None:
        return self._by_id.get(image_id)

    async def add(self, image: Image) -> None:
        self._by_id[image.id] = image

    async def update(self, image: Image) -> None:
        self._by_id[image.id] = image

    async def list_for_owner(self, owner_id: uuid.UUID, *, limit: int = 50, offset: int = 0) -> list[Image]:
        owned = [img for img in self._by_id.values() if img.owner_id == owner_id]
        owned.sort(key=lambda img: img.created_at, reverse=True)
        return owned[offset : offset + limit]


class FakeProcessingJobRepository(ProcessingJobRepository):
    def __init__(self) -> None:
        self._by_id: dict[uuid.UUID, ProcessingJob] = {}

    async def get_by_id(self, job_id: uuid.UUID) -> ProcessingJob | None:
        return self._by_id.get(job_id)

    async def add(self, job: ProcessingJob) -> None:
        self._by_id[job.id] = job

    async def update(self, job: ProcessingJob) -> None:
        self._by_id[job.id] = job

    async def get_latest_for_image(self, image_id: uuid.UUID) -> ProcessingJob | None:
        matching = [j for j in self._by_id.values() if j.image_id == image_id]
        if not matching:
            return None
        return max(matching, key=lambda j: j.created_at)


class FakeObjectStorageClient(ObjectStorageClient):
    def __init__(self, *, existing_keys: set[str] | None = None) -> None:
        self.existing_keys = existing_keys or set()
        self.deleted_keys: list[str] = []

    def generate_upload_url(self, key: str, content_type: str, expires_in_seconds: int = 900) -> str:
        return f"https://fake-storage.test/upload/{key}"

    def generate_download_url(self, key: str, expires_in_seconds: int = 900) -> str:
        return f"https://fake-storage.test/download/{key}"

    def object_exists(self, key: str) -> bool:
        return key in self.existing_keys

    def delete_object(self, key: str) -> None:
        self.deleted_keys.append(key)
        self.existing_keys.discard(key)
