"""
Automatic Annotation Engine (Teacher-Student workflow).

Per Prompt 06 Part 3 (3.2.B): use high-performance foundation models as
"teachers" to auto-annotate raw images, then route by confidence via the
Active Learning Selector. Per the module's explicit instruction ("do not
hard-code the annotation models... treat Annotation Models as a plugin
library"), the teacher is any registered `AIModel` looked up by registry
key -- swapping SAM 2 for a newer segmentation model is a config change,
identical to how `TrainingOrchestrator` treats `Trainer` implementations.
"""

from dataclasses import dataclass

from src.core.ai_orchestrator.abstractions import AIModel, InferenceRequest, TaskType
from src.core.ai_orchestrator.dataset.active_learning import ActiveLearningSelector, SampleEvaluation
from src.core.ai_orchestrator.dataset.catalog import (
    AnnotationMethod,
    DatasetCatalog,
    DatasetCatalogEntry,
    DatasetTier,
)
from src.logging.logger import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class AnnotationOutcome:
    """Result of auto-annotating one sample.

    Attributes:
        sample_id: The annotated sample's identifier.
        evaluation: The Active Learning Selector's confidence-based disposition.
        annotation_output: The teacher model's raw output (task-specific,
            e.g. a mask reference for SAM 2) -- stored by the caller
            wherever annotation payloads live; this service only decides
            *where the sample should go*, not how its annotation is persisted.
    """

    sample_id: str
    evaluation: SampleEvaluation
    annotation_output: object


class AnnotationService:
    """Auto-annotates raw samples using a configurable teacher model, then catalogs by tier.

    The "swap the teacher model as newer ones are released" requirement is
    satisfied by taking the teacher as a constructor argument (any
    `AIModel`) rather than importing a specific adapter class -- callers
    construct this with whichever registered model they want as teacher
    today (e.g. `registry.get_adapter("sam2@2.1-hiera-large")`).
    """

    def __init__(
        self,
        teacher_model: AIModel,
        catalog: DatasetCatalog,
        selector: ActiveLearningSelector | None = None,
    ) -> None:
        self._teacher = teacher_model
        self._catalog = catalog
        self._selector = selector or ActiveLearningSelector()

    async def annotate(
        self, sample_id: str, storage_uri: str, task_type: TaskType, origin_source: str
    ) -> AnnotationOutcome:
        """Runs the teacher model on one raw sample and catalogs it by confidence tier.

        Args:
            sample_id: Identifier for this sample.
            storage_uri: Pointer to the raw image (never loaded into this
                service directly beyond what the teacher model itself needs).
            task_type: Which annotation task the teacher model performs
                (e.g. SEGMENTATION for SAM 2, OBJECT_DETECTION for Grounding DINO).
            origin_source: Where this raw sample came from, for the catalog entry.

        Returns:
            The AnnotationOutcome, including which tier the sample landed in.
        """
        request = InferenceRequest(task_type=task_type, payload={"image_uri": storage_uri})
        result = await self._teacher.predict(request)

        evaluation = self._selector.evaluate(sample_id, result.confidence)

        tier = {
            "gold": DatasetTier.GOLD,
            "human_review": DatasetTier.SILVER,  # pending review, not yet Bronze (it does have an annotation)
            "silver": DatasetTier.SILVER,
        }[evaluation.disposition.value]

        entry = DatasetCatalogEntry(
            sample_id=sample_id,
            storage_uri=storage_uri,
            tier=tier,
            origin_source=origin_source,
            annotation_method=AnnotationMethod.MODEL_GENERATED,
        )
        self._catalog.add(entry)

        logger.info(
            "sample_auto_annotated",
            extra={
                "extra_fields": {
                    "sample_id": sample_id,
                    "confidence": result.confidence,
                    "disposition": evaluation.disposition.value,
                    "teacher_model": result.model_id,
                }
            },
        )

        return AnnotationOutcome(sample_id=sample_id, evaluation=evaluation, annotation_output=result.output)
