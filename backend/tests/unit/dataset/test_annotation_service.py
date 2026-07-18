"""
Unit tests for src.core.ai_orchestrator.dataset.annotation_service.
"""

from src.core.ai_orchestrator.abstractions import ModelMetadata, ModelSource, ModelStatus, TaskType
from src.core.ai_orchestrator.dataset.annotation_service import AnnotationService
from src.core.ai_orchestrator.dataset.catalog import AnnotationMethod, DatasetCatalog, DatasetTier
from tests.unit.ai_orchestrator.fakes import FakeAIModel


def _teacher_meta(confidence_model_id: str) -> ModelMetadata:
    return ModelMetadata(
        model_id=confidence_model_id,
        version="1.0",
        task_type=TaskType.SEGMENTATION,
        source=ModelSource.FOUNDATION,
        architecture="test-teacher",
        weights_uri="/fake",
        status=ModelStatus.CHAMPION,
    )


async def test_high_confidence_annotation_lands_in_gold():
    teacher = FakeAIModel(_teacher_meta("sam2"), confidence=0.95)
    catalog = DatasetCatalog()
    service = AnnotationService(teacher, catalog)

    outcome = await service.annotate("sample-1", "s3://raw/sample-1.png", TaskType.SEGMENTATION, "user_upload")

    assert outcome.evaluation.disposition.value == "gold"
    entry = catalog.get("sample-1")
    assert entry.tier == DatasetTier.GOLD
    assert entry.annotation_method == AnnotationMethod.MODEL_GENERATED


async def test_low_confidence_annotation_lands_in_silver_pending_review():
    teacher = FakeAIModel(_teacher_meta("sam2"), confidence=0.3)
    catalog = DatasetCatalog()
    service = AnnotationService(teacher, catalog)

    outcome = await service.annotate("sample-2", "s3://raw/sample-2.png", TaskType.SEGMENTATION, "user_upload")

    assert outcome.evaluation.disposition.value == "human_review"
    entry = catalog.get("sample-2")
    assert entry.tier == DatasetTier.SILVER  # awaiting review, still cataloged


async def test_annotation_records_the_origin_source():
    teacher = FakeAIModel(_teacher_meta("sam2"), confidence=0.95)
    catalog = DatasetCatalog()
    service = AnnotationService(teacher, catalog)

    await service.annotate("sample-3", "s3://raw/sample-3.png", TaskType.SEGMENTATION, "web_scrape_batch_7")

    assert catalog.get("sample-3").origin_source == "web_scrape_batch_7"
