"""
Unit tests for src.application.images.confirm_upload.
"""

import uuid

import pytest

from src.application.images.confirm_upload import ConfirmUploadUseCase
from src.domain.imaging.entities import Image
from src.domain.imaging.exceptions import ImageNotFoundError, ImageNotOwnedError
from src.domain.imaging.value_objects import ImageStatus
from src.exceptions.base import ValidationError
from tests.unit.imaging.fakes import FakeImageRepository, FakeObjectStorageClient


def _pending_image(owner_id: uuid.UUID, storage_key: str = "uploads/x/y") -> Image:
    return Image(
        owner_id=owner_id,
        original_filename="cat.png",
        content_type="image/png",
        size_bytes=1024,
        storage_key=storage_key,
    )


async def test_confirm_upload_marks_uploaded_when_object_exists():
    owner_id = uuid.uuid4()
    image = _pending_image(owner_id)
    image_repo = FakeImageRepository()
    await image_repo.add(image)
    storage = FakeObjectStorageClient(existing_keys={image.storage_key})

    await ConfirmUploadUseCase(image_repo, storage).execute(owner_id, image.id)

    updated = await image_repo.get_by_id(image.id)
    assert updated.status == ImageStatus.UPLOADED


async def test_confirm_upload_rejects_when_object_missing():
    owner_id = uuid.uuid4()
    image = _pending_image(owner_id)
    image_repo = FakeImageRepository()
    await image_repo.add(image)
    storage = FakeObjectStorageClient()  # no keys registered

    with pytest.raises(ValidationError):
        await ConfirmUploadUseCase(image_repo, storage).execute(owner_id, image.id)

    unchanged = await image_repo.get_by_id(image.id)
    assert unchanged.status == ImageStatus.PENDING_UPLOAD


async def test_confirm_upload_rejects_unknown_image():
    with pytest.raises(ImageNotFoundError):
        await ConfirmUploadUseCase(FakeImageRepository(), FakeObjectStorageClient()).execute(
            uuid.uuid4(), uuid.uuid4()
        )


async def test_confirm_upload_rejects_wrong_owner():
    owner_id = uuid.uuid4()
    image = _pending_image(owner_id)
    image_repo = FakeImageRepository()
    await image_repo.add(image)
    storage = FakeObjectStorageClient(existing_keys={image.storage_key})

    with pytest.raises(ImageNotOwnedError):
        await ConfirmUploadUseCase(image_repo, storage).execute(uuid.uuid4(), image.id)
