"""
Unit tests for src.application.images.get_image.
"""

import uuid

import pytest

from src.application.images.get_image import GetDownloadUrlUseCase, GetImageUseCase, ListImagesUseCase
from src.domain.imaging.entities import Image, ProcessingJob
from src.domain.imaging.exceptions import ImageNotFoundError, ImageNotOwnedError, ResultNotAvailableError
from src.domain.imaging.value_objects import ImageStatus, JobStatus
from tests.unit.imaging.fakes import FakeImageRepository, FakeObjectStorageClient, FakeProcessingJobRepository


def _image(owner_id: uuid.UUID, status=ImageStatus.UPLOADED) -> Image:
    return Image(
        owner_id=owner_id,
        original_filename="cat.png",
        content_type="image/png",
        size_bytes=1024,
        storage_key="uploads/x/y",
        status=status,
    )


async def test_get_image_includes_latest_job_status():
    owner_id = uuid.uuid4()
    image = _image(owner_id, status=ImageStatus.COMPLETED)
    image_repo = FakeImageRepository()
    job_repo = FakeProcessingJobRepository()
    await image_repo.add(image)
    job = ProcessingJob(image_id=image.id, task_type="background_removal", status=JobStatus.SUCCEEDED)
    await job_repo.add(job)

    result = await GetImageUseCase(image_repo, job_repo).execute(owner_id, image.id)

    assert result.status == "completed"
    assert result.latest_job_status == "succeeded"


async def test_get_image_includes_latest_job_confidence():
    """A UI consuming this must be able to tell a real result from a
    degraded circuit-breaker-fallback result -- see the images module
    README's Security Considerations on why status alone isn't enough."""
    owner_id = uuid.uuid4()
    image = _image(owner_id, status=ImageStatus.COMPLETED)
    image_repo = FakeImageRepository()
    job_repo = FakeProcessingJobRepository()
    await image_repo.add(image)
    job = ProcessingJob(image_id=image.id, task_type="background_removal")
    job.mark_succeeded(model_used="passthrough@1.0", confidence=0.0, result_storage_key="results/x/y")
    await job_repo.add(job)

    result = await GetImageUseCase(image_repo, job_repo).execute(owner_id, image.id)

    assert result.latest_job_confidence == 0.0


async def test_get_image_confidence_is_none_when_no_job_exists():
    owner_id = uuid.uuid4()
    image = _image(owner_id)
    image_repo = FakeImageRepository()
    await image_repo.add(image)

    result = await GetImageUseCase(image_repo, FakeProcessingJobRepository()).execute(owner_id, image.id)

    assert result.latest_job_confidence is None


async def test_get_image_rejects_unknown_image():
    with pytest.raises(ImageNotFoundError):
        await GetImageUseCase(FakeImageRepository(), FakeProcessingJobRepository()).execute(
            uuid.uuid4(), uuid.uuid4()
        )


async def test_get_image_rejects_wrong_owner():
    image = _image(uuid.uuid4())
    image_repo = FakeImageRepository()
    await image_repo.add(image)

    with pytest.raises(ImageNotOwnedError):
        await GetImageUseCase(image_repo, FakeProcessingJobRepository()).execute(uuid.uuid4(), image.id)


async def test_list_images_returns_only_the_owners_images_newest_first():
    owner_id = uuid.uuid4()
    other_owner = uuid.uuid4()
    image_repo = FakeImageRepository()
    job_repo = FakeProcessingJobRepository()

    import time

    older = _image(owner_id)
    await image_repo.add(older)
    time.sleep(0.001)
    newer = _image(owner_id)
    await image_repo.add(newer)
    await image_repo.add(_image(other_owner))

    results = await ListImagesUseCase(image_repo, job_repo).execute(owner_id)

    assert [r.id for r in results] == [newer.id, older.id]


async def test_get_download_url_original_variant():
    owner_id = uuid.uuid4()
    image = _image(owner_id)
    image_repo = FakeImageRepository()
    await image_repo.add(image)
    storage = FakeObjectStorageClient()

    result = await GetDownloadUrlUseCase(image_repo, FakeProcessingJobRepository(), storage).execute(
        owner_id, image.id, variant="original"
    )

    assert image.storage_key in result.download_url


async def test_get_download_url_processed_variant_requires_a_succeeded_job():
    owner_id = uuid.uuid4()
    image = _image(owner_id)
    image_repo = FakeImageRepository()
    job_repo = FakeProcessingJobRepository()
    await image_repo.add(image)
    storage = FakeObjectStorageClient()

    with pytest.raises(ResultNotAvailableError):
        await GetDownloadUrlUseCase(image_repo, job_repo, storage).execute(
            owner_id, image.id, variant="processed"
        )


async def test_get_download_url_processed_variant_succeeds_after_job_completes():
    owner_id = uuid.uuid4()
    image = _image(owner_id)
    image_repo = FakeImageRepository()
    job_repo = FakeProcessingJobRepository()
    await image_repo.add(image)
    job = ProcessingJob(image_id=image.id, task_type="background_removal")
    job.mark_succeeded(model_used="champ@1.0", confidence=0.9, result_storage_key="results/x/y")
    await job_repo.add(job)
    storage = FakeObjectStorageClient()

    result = await GetDownloadUrlUseCase(image_repo, job_repo, storage).execute(
        owner_id, image.id, variant="processed"
    )

    assert "results/x/y" in result.download_url


async def test_get_download_url_rejects_unknown_variant():
    owner_id = uuid.uuid4()
    image = _image(owner_id)
    image_repo = FakeImageRepository()
    await image_repo.add(image)

    with pytest.raises(ValueError):
        await GetDownloadUrlUseCase(image_repo, FakeProcessingJobRepository(), FakeObjectStorageClient()).execute(
            owner_id, image.id, variant="thumbnail"
        )
