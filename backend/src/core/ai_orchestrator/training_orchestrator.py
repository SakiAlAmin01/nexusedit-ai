"""
Training orchestrator: dataset quality gate + generic training-job runner.

Per Prompt 06 (1.3.C, "Data Sovereignty & Growth") and 1.5's north star,
this module implements the parts of the automated retraining loop that are
genuinely infrastructure — the quality gate, the trainer protocol, and the
challenger registration/promotion handoff — as real, tested code. The
`Trainer` protocol's concrete implementation (the actual PyTorch training
loop for a specific architecture) is deliberately left to be supplied per
model family once real datasets and GPU infrastructure exist; wiring in a
fake trainer here would produce numbers with no meaning. See the module
README's "What's Real vs. What's a Contract" section.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol

from src.core.ai_orchestrator.abstractions import (
    Evaluator,
    ModelMetadata,
    ModelSource,
    ModelStatus,
    TaskType,
)
from src.core.ai_orchestrator.exceptions import DatasetQualityGateError
from src.core.ai_orchestrator.promotion import AutoPromotionService
from src.core.ai_orchestrator.registry import ModelRegistry
from src.logging.logger import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class DatasetSample:
    """One candidate training sample awaiting the quality gate.

    Attributes:
        uri: Location of the sample (object storage URI).
        width: Image width in pixels.
        height: Image height in pixels.
        contrast_score: A 0.0-1.0 contrast metric (e.g. normalized RMS
            contrast) — catches near-blank or washed-out images.
        annotation_confidence: Confidence score of the sample's label/mask,
            e.g. from the annotation tool or a pre-labeling model.
    """

    uri: str
    width: int
    height: int
    contrast_score: float
    annotation_confidence: float


@dataclass(frozen=True, slots=True)
class QualityGateConfig:
    """Thresholds for the automated dataset quality gate (Prompt 06, 1.3.C).

    Attributes:
        min_resolution: Minimum (width, height) in pixels.
        min_contrast_score: Minimum acceptable contrast score.
        min_annotation_confidence: Minimum acceptable label/mask confidence.
    """

    min_resolution: tuple[int, int] = (256, 256)
    min_contrast_score: float = 0.1
    min_annotation_confidence: float = 0.7


class DatasetQualityGate:
    """Rejects candidate training samples that don't meet minimum quality bars.

    Per Prompt 06 (1.3.C): "No data enters the training set without passing
    automated quality validation." This gate runs per-sample so a training
    job can report exactly what was rejected and why, rather than a single
    pass/fail for the whole batch.
    """

    def __init__(self, config: QualityGateConfig | None = None) -> None:
        self._config = config or QualityGateConfig()

    def validate(self, sample: DatasetSample) -> None:
        """Validates a single sample, raising if it fails any check.

        Args:
            sample: The candidate sample to validate.

        Raises:
            DatasetQualityGateError: If any quality check fails, with a
                message identifying which one.
        """
        min_w, min_h = self._config.min_resolution
        if sample.width < min_w or sample.height < min_h:
            raise DatasetQualityGateError(
                f"resolution {sample.width}x{sample.height} below minimum {min_w}x{min_h} ({sample.uri})"
            )
        if sample.contrast_score < self._config.min_contrast_score:
            raise DatasetQualityGateError(
                f"contrast score {sample.contrast_score:.3f} below minimum "
                f"{self._config.min_contrast_score} ({sample.uri})"
            )
        if sample.annotation_confidence < self._config.min_annotation_confidence:
            raise DatasetQualityGateError(
                f"annotation confidence {sample.annotation_confidence:.3f} below minimum "
                f"{self._config.min_annotation_confidence} ({sample.uri})"
            )

    def filter_valid(self, samples: list[DatasetSample]) -> tuple[list[DatasetSample], list[str]]:
        """Splits a batch of samples into accepted and rejected-with-reason.

        Args:
            samples: Candidate samples to validate.

        Returns:
            A tuple of (accepted samples, list of "uri: reason" strings for rejected ones).
        """
        accepted: list[DatasetSample] = []
        rejections: list[str] = []
        for sample in samples:
            try:
                self.validate(sample)
                accepted.append(sample)
            except DatasetQualityGateError as exc:
                rejections.append(f"{sample.uri}: {exc.message}")
        return accepted, rejections


class Trainer(Protocol):
    """Contract a concrete training implementation must satisfy.

    This is a Protocol, not an ABC, deliberately — training code for a
    diffusion model, a segmentation transformer, and a GAN look nothing
    alike internally, but the orchestrator only needs this much of a
    contract to sequence dataset prep -> train -> evaluate -> register.
    Implement one per model architecture as Phase 7 integrates real
    training (e.g. `Sam2FineTuner`, `RmbgFineTuner`), each wrapping that
    model family's actual training loop (PyTorch Lightning, HF Trainer, etc.).
    """

    def train(self, dataset_signature: str, base_weights_uri: str) -> str:
        """Runs training/fine-tuning and returns the URI of the resulting weights."""
        ...

    def evaluate(self, weights_uri: str, evaluator: Evaluator) -> list[float]:
        """Runs the trained weights against the held-out benchmark set, returning per-sample scores."""
        ...


@dataclass(frozen=True, slots=True)
class TrainingJobResult:
    """Outcome of one training-orchestration run."""

    challenger_key: str
    rejected_sample_count: int
    promoted: bool
    promotion_detail: str


class TrainingOrchestrator:
    """Sequences the full autonomous retrain -> evaluate -> promote loop.

    Per the requirement that a custom model "trains itself automatically
    over time" and gets promoted "if it works better": this class is what a
    scheduled job (see `scheduler.py`) invokes. It never promotes directly —
    it always goes through `AutoPromotionService`, so the statistical
    significance bar in `promotion.py` applies uniformly whether triggered
    manually or by the scheduler.
    """

    def __init__(
        self,
        registry: ModelRegistry,
        quality_gate: DatasetQualityGate,
        evaluator: Evaluator,
        promotion_service: AutoPromotionService,
    ) -> None:
        self._registry = registry
        self._quality_gate = quality_gate
        self._evaluator = evaluator
        self._promotion_service = promotion_service

    def run(
        self,
        task_type: TaskType,
        candidate_samples: list[DatasetSample],
        trainer: Trainer,
        dataset_signature: str,
        challenger_version: str,
        model_id: str,
        architecture: str,
    ) -> TrainingJobResult:
        """Runs one full training-orchestration cycle.

        Args:
            task_type: Which task this training run targets.
            candidate_samples: Raw candidate training samples, pre-quality-gate.
            trainer: The concrete `Trainer` implementation for this model architecture.
            dataset_signature: Version identifier for the (post-gate) dataset,
                e.g. a DVC commit hash — recorded in the resulting model's metadata.
            challenger_version: Version string for the resulting model artifact.
            model_id: Stable model identifier (e.g. "custom-seg").
            architecture: Architecture description recorded in metadata.

        Returns:
            The job's outcome, including whether the resulting challenger was promoted.
        """
        accepted, rejections = self._quality_gate.filter_valid(candidate_samples)
        for reason in rejections:
            logger.warning("training_sample_rejected", extra={"extra_fields": {"reason": reason}})

        if not accepted:
            raise DatasetQualityGateError(
                f"all {len(candidate_samples)} candidate samples were rejected; no training data to use"
            )

        logger.info(
            "training_job_started",
            extra={
                "extra_fields": {
                    "model_id": model_id,
                    "accepted_samples": len(accepted),
                    "rejected_samples": len(rejections),
                }
            },
        )

        champion_meta = self._registry.get_champion(task_type)
        weights_uri = trainer.train(dataset_signature, champion_meta.weights_uri)
        challenger_scores = trainer.evaluate(weights_uri, self._evaluator)

        challenger_metadata = ModelMetadata(
            model_id=model_id,
            version=challenger_version,
            task_type=task_type,
            source=ModelSource.CUSTOM,
            architecture=architecture,
            weights_uri=weights_uri,
            dataset_signature=dataset_signature,
            benchmarks={self._evaluator.metric_name: sum(challenger_scores) / len(challenger_scores)},
            status=ModelStatus.CHALLENGER,
            registered_at=datetime.now(timezone.utc),
        )
        self._registry.register_metadata(challenger_metadata)

        champion_scores = trainer.evaluate(champion_meta.weights_uri, self._evaluator)

        try:
            comparison = self._promotion_service.evaluate_and_promote(
                challenger_metadata.registry_key, champion_scores, challenger_scores
            )
            return TrainingJobResult(
                challenger_key=challenger_metadata.registry_key,
                rejected_sample_count=len(rejections),
                promoted=True,
                promotion_detail=f"delta={comparison.delta:.4f}, p={comparison.p_value:.4f}",
            )
        except Exception as exc:  # noqa: BLE001 -- any promotion failure is reported on the result, not raised, so the job as a whole is recorded as "ran, didn't promote" rather than "crashed"
            return TrainingJobResult(
                challenger_key=challenger_metadata.registry_key,
                rejected_sample_count=len(rejections),
                promoted=False,
                promotion_detail=str(exc),
            )
