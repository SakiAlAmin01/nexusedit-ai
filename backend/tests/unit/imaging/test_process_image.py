"""
Unit tests for src.application.images.process_image.

This is where the imaging bounded context meets the AI Orchestrator --
tests use the *real* InferenceRouter and CircuitBreaker (not fakes of
those), wired to FakeAIModel primaries/fallbacks, so the actual integration
seam between the two bounded contexts is exercised, not just each side in isolation.
"""

import uuid

import pytest

from src.application.images.dto import ProcessImageInput
from src.application.images.process_image import ProcessImageUseCase
from src.core.ai_orchestrator.abstractions import ModelMetadata, ModelSource, ModelStatus, TaskType
from src.core.ai_orchestrator.circuit_breaker import CircuitBreaker
from src.core.ai_orchestrator.registry import ModelRegistry
from src.core.ai_orchestrator.router import InferenceRouter
from src.domain.imaging.entities import Image
from src.domain.imaging.exceptions import ImageNotFoundError, ImageNotOwnedError, ImageNotUploadedError
from src.domain.imaging.value_objects import ImageStatus, JobStatus
from tests.unit.ai_orchestrator.fakes import FakeAIModel
from tests.unit.imaging.fakes import FakeImageRepository, FakeObjectStorageClient, FakeProcessingJobRepository


def _uploaded_image(owner_id: uuid.UUID) -> Image:
    return Image(
        owner_id=owner_id,
        original_filename="cat.png",
        content_type="image/png",
        size_bytes=1024,
        storage_key="uploads/x/y",
        status=ImageStatus.UPLOADED,
    )


def _model_meta(model_id: str, status=ModelStatus.CHAMPION) -> ModelMetadata:
    return ModelMetadata(
        model_id=model_id,
        version="1.0",
        task_type=TaskType.BACKGROUND_REMOVAL,
        source=ModelSource.FOUNDATION,
        architecture="test",
        weights_uri="/fake",
        status=status,
    )


async def _build_use_case_with_direct_champion(confidence=0.9, fail=False):
    registry = ModelRegistry()
    meta = _model_meta("champ")
    registry.register_metadata(meta)
    registry.register_adapter(meta.registry_key, FakeAIModel(meta, confidence=confidence, should_fail=fail))
    router = InferenceRouter(registry)

    image_repo = FakeImageRepository()
    job_repo = FakeProcessingJobRepository()
    storage = FakeObjectStorageClient()
    return ProcessImageUseCase(image_repo, job_repo, storage, router), image_repo, job_repo


async def test_process_image_succeeds_and_updates_image_and_job():
    use_case, image_repo, job_repo = await _build_use_case_with_direct_champion()
    owner_id = uuid.uuid4()
    image = _uploaded_image(owner_id)
    await image_repo.add(image)

    result = await use_case.execute(
        ProcessImageInput(owner_id=owner_id, image_id=image.id, task_type="background_removal")
    )

    assert result.status == "succeeded"
    assert result.model_used == "champ@1.0"

    updated_image = await image_repo.get_by_id(image.id)
    assert updated_image.status == ImageStatus.COMPLETED

    job = await job_repo.get_by_id(result.job_id)
    assert job.status == JobStatus.SUCCEEDED


async def test_process_image_rejects_unknown_image():
    use_case, _, _ = await _build_use_case_with_direct_champion()

    with pytest.raises(ImageNotFoundError):
        await use_case.execute(
            ProcessImageInput(owner_id=uuid.uuid4(), image_id=uuid.uuid4(), task_type="background_removal")
        )


async def test_process_image_rejects_wrong_owner():
    use_case, image_repo, _ = await _build_use_case_with_direct_champion()
    image = _uploaded_image(uuid.uuid4())
    await image_repo.add(image)

    with pytest.raises(ImageNotOwnedError):
        await use_case.execute(
            ProcessImageInput(owner_id=uuid.uuid4(), image_id=image.id, task_type="background_removal")
        )


async def test_process_image_rejects_image_still_pending_upload():
    use_case, image_repo, _ = await _build_use_case_with_direct_champion()
    owner_id = uuid.uuid4()
    image = Image(
        owner_id=owner_id,
        original_filename="cat.png",
        content_type="image/png",
        size_bytes=1024,
        storage_key="uploads/x/y",
        status=ImageStatus.PENDING_UPLOAD,
    )
    await image_repo.add(image)

    with pytest.raises(ImageNotUploadedError):
        await use_case.execute(
            ProcessImageInput(owner_id=owner_id, image_id=image.id, task_type="background_removal")
        )


async def test_process_image_rejects_unrecognized_task_type():
    use_case, image_repo, _ = await _build_use_case_with_direct_champion()
    owner_id = uuid.uuid4()
    image = _uploaded_image(owner_id)
    await image_repo.add(image)

    with pytest.raises(ValueError):
        await use_case.execute(
            ProcessImageInput(owner_id=owner_id, image_id=image.id, task_type="not_a_real_task")
        )


async def test_process_image_records_failure_when_inference_errors_with_no_fallback():
    use_case, image_repo, job_repo = await _build_use_case_with_direct_champion(fail=True)
    owner_id = uuid.uuid4()
    image = _uploaded_image(owner_id)
    await image_repo.add(image)

    result = await use_case.execute(
        ProcessImageInput(owner_id=owner_id, image_id=image.id, task_type="background_removal")
    )

    assert result.status == "failed"
    assert result.error_message is not None

    updated_image = await image_repo.get_by_id(image.id)
    assert updated_image.status == ImageStatus.FAILED


async def test_process_image_succeeds_via_circuit_breaker_fallback_when_primary_fails():
    """Exercises the real integration seam: ProcessImageUseCase -> InferenceRouter
    -> CircuitBreaker -> fallback AIModel, all real objects, only the AIModel is a fake."""
    registry = ModelRegistry()
    primary_meta = _model_meta("primary")
    fallback_meta = _model_meta("fallback", status=ModelStatus.EXPERIMENTAL)
    registry.register_metadata(primary_meta)
    registry.register_metadata(fallback_meta)

    primary = FakeAIModel(primary_meta, should_fail=True)
    fallback = FakeAIModel(fallback_meta, confidence=0.0)
    breaker = CircuitBreaker(primary, fallback)
    router = InferenceRouter(registry)
    router.register_circuit_breaker(TaskType.BACKGROUND_REMOVAL, breaker)

    image_repo = FakeImageRepository()
    job_repo = FakeProcessingJobRepository()
    use_case = ProcessImageUseCase(image_repo, job_repo, FakeObjectStorageClient(), router)

    owner_id = uuid.uuid4()
    image = _uploaded_image(owner_id)
    await image_repo.add(image)

    result = await use_case.execute(
        ProcessImageInput(owner_id=owner_id, image_id=image.id, task_type="background_removal")
    )

    assert result.status == "succeeded"
    assert result.model_used == "fallback@1.0"
    assert result.confidence == 0.0
