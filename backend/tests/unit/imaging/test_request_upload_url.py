"""
Unit tests for src.application.images.request_upload_url.
"""

import uuid

import pytest

from src.application.images.dto import RequestUploadUrlInput
from src.application.images.request_upload_url import RequestUploadUrlUseCase
from src.domain.imaging.exceptions import FileTooLargeError, UnsupportedContentTypeError
from src.domain.imaging.value_objects import ImageStatus
from tests.unit.imaging.fakes import FakeImageRepository, FakeObjectStorageClient


async def test_request_upload_url_creates_a_pending_image_and_returns_a_url():
    image_repo = FakeImageRepository()
    storage = FakeObjectStorageClient()
    use_case = RequestUploadUrlUseCase(image_repo, storage)
    owner_id = uuid.uuid4()

    result = await use_case.execute(
        RequestUploadUrlInput(owner_id=owner_id, filename="cat.png", content_type="image/png", size_bytes=1024)
    )

    assert result.upload_url.startswith("https://fake-storage.test/upload/")
    stored = await image_repo.get_by_id(result.image_id)
    assert stored is not None
    assert stored.status == ImageStatus.PENDING_UPLOAD
    assert stored.owner_id == owner_id


async def test_request_upload_url_rejects_unsupported_content_type():
    use_case = RequestUploadUrlUseCase(FakeImageRepository(), FakeObjectStorageClient())

    with pytest.raises(UnsupportedContentTypeError):
        await use_case.execute(
            RequestUploadUrlInput(
                owner_id=uuid.uuid4(), filename="doc.pdf", content_type="application/pdf", size_bytes=1024
            )
        )


async def test_request_upload_url_rejects_oversized_file():
    use_case = RequestUploadUrlUseCase(FakeImageRepository(), FakeObjectStorageClient())

    with pytest.raises(FileTooLargeError):
        await use_case.execute(
            RequestUploadUrlInput(
                owner_id=uuid.uuid4(),
                filename="huge.png",
                content_type="image/png",
                size_bytes=100 * 1024 * 1024,
            )
        )


async def test_request_upload_url_rejects_non_positive_size():
    use_case = RequestUploadUrlUseCase(FakeImageRepository(), FakeObjectStorageClient())

    with pytest.raises(FileTooLargeError):
        await use_case.execute(
            RequestUploadUrlInput(owner_id=uuid.uuid4(), filename="x.png", content_type="image/png", size_bytes=0)
        )
