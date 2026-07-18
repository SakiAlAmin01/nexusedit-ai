"""
Core AI orchestrator abstractions.

Per Prompt 06 (1.4, "Abstraction"): every concrete model — whether a
pretrained foundation model adapter (RMBG-2.0, SAM 2, ...) or a
proprietary custom-trained model — implements `AIModel`. Nothing else in
the codebase (router, registry, circuit breaker, API layer) ever depends on
a concrete model class; everything depends on this interface. Swapping
RMBG-2.0 for a custom segmentation model is a registry/config change, never
a code change, per the Strategy Pattern requirement in 1.4.
"""

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class TaskType(str, Enum):
    """Every AI task the platform supports. Extend as new capabilities ship."""

    BACKGROUND_REMOVAL = "background_removal"
    SEGMENTATION = "segmentation"
    OBJECT_DETECTION = "object_detection"
    UPSCALING = "upscaling"
    FACE_RESTORATION = "face_restoration"
    INPAINTING = "inpainting"
    BACKGROUND_GENERATION = "background_generation"
    GUIDED_GENERATION = "guided_generation"


class ModelStatus(str, Enum):
    """A model's lifecycle stage in the registry.

    CHAMPION: currently serving production traffic for its task.
    CHALLENGER: candidate under evaluation against the champion; not yet
        serving production traffic (see `promotion.py`).
    EXPERIMENTAL: registered for manual testing/benchmarking only; the
        router will never select it automatically.
    RETIRED: no longer selectable; kept in the registry for audit history
        and potential rollback.
    """

    CHAMPION = "champion"
    CHALLENGER = "challenger"
    EXPERIMENTAL = "experimental"
    RETIRED = "retired"


class ModelSource(str, Enum):
    """Distinguishes foundation (pretrained, third-party) from proprietary models."""

    FOUNDATION = "foundation"
    CUSTOM = "custom"


@dataclass(frozen=True, slots=True)
class ModelMetadata:
    """Registry metadata for a single model version.

    Per Prompt 06 (1.3.B): every model, pretrained or custom, is
    version-controlled with this metadata — architecture, training dataset
    signature, benchmarks, and license requirements are not optional.

    Attributes:
        model_id: Stable identifier, e.g. "rmbg-2.0" or "custom-seg".
        version: Semantic version of this specific artifact, e.g. "2.0.1".
        task_type: Which `TaskType` this model serves.
        source: Foundation (third-party pretrained) or custom (proprietary).
        architecture: Short architecture description, e.g. "BiRefNet" or "SAM2-Hiera-L".
        dataset_signature: Hash/identifier of the training dataset version
            (DVC commit hash or equivalent) that produced this artifact.
            None for foundation models we didn't train ourselves.
        benchmarks: Metric name -> value, e.g. {"iou": 0.94, "inference_ms_p50": 120}.
        license: The model's license identifier, e.g. "Apache-2.0", "CreativeML Open RAIL-M".
        status: Current lifecycle stage.
        registered_at: When this version was registered.
        weights_uri: Environment-variable-driven location of the model
            weights (local path, S3 URI, or HF Hub ID) — never hardcoded
            per Prompt 06 (1.4, "Configurability").
    """

    model_id: str
    version: str
    task_type: TaskType
    source: ModelSource
    architecture: str
    weights_uri: str
    dataset_signature: str | None = None
    benchmarks: dict[str, float] = field(default_factory=dict)
    license: str = "unspecified"
    status: ModelStatus = ModelStatus.EXPERIMENTAL
    registered_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def registry_key(self) -> str:
        """Unique key combining model_id and version, e.g. 'rmbg-2.0@2.0.1'."""
        return f"{self.model_id}@{self.version}"


@dataclass(frozen=True, slots=True)
class InferenceRequest:
    """A single inference request routed through the orchestrator.

    Attributes:
        request_id: Unique ID for tracing this request across router,
            circuit breaker, and adapter logs (joins with the API's
            correlation ID).
        task_type: What kind of AI operation is being requested.
        payload: Task-specific input (e.g. image bytes/URI, prompt text).
            Deliberately untyped here — each adapter defines and validates
            its own expected payload shape.
        constraints: Optional routing preferences, e.g. {"max_latency_ms": 500}
            or {"prefer": "accuracy"} vs {"prefer": "speed"}.
    """

    task_type: TaskType
    payload: dict[str, Any]
    request_id: uuid.UUID = field(default_factory=uuid.uuid4)
    constraints: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class PredictionResult:
    """The normalized output of any model's `predict()` call.

    Every adapter, regardless of the underlying library's native output
    format, maps its result into this shape — this is what makes cascading
    and circuit-breaker fallback possible without task-specific glue code.

    Attributes:
        output: The task-specific result (e.g. a mask array reference, an
            image URI, generated text) — untyped for the same reason as
            `InferenceRequest.payload`.
        confidence: A 0.0-1.0 self-reported confidence score. Adapters that
            wrap models without a native confidence score must derive a
            reasonable proxy (see each adapter's docstring) rather than
            hardcoding 1.0, since the circuit breaker and cascading logic
            both depend on this being meaningful.
        latency_ms: Wall-clock inference time, for router cost/latency decisions.
        model_id: Which registered model produced this result.
        model_version: Which version of that model.
    """

    output: Any
    confidence: float
    latency_ms: float
    model_id: str
    model_version: str


class AIModel(ABC):
    """Base interface every model adapter must implement.

    Concrete examples: `RmbgAdapter`, `Sam2Adapter`, `CustomSegModelAdapter`.
    Nothing outside `core/ai_orchestrator` should ever import a concrete
    adapter class directly — always go through `ModelRegistry`/`InferenceRouter`.
    """

    @property
    @abstractmethod
    def metadata(self) -> ModelMetadata:
        """Returns this model's registry metadata."""
        raise NotImplementedError

    @abstractmethod
    async def predict(self, request: InferenceRequest) -> PredictionResult:
        """Runs inference for a single request.

        Args:
            request: The task input and any routing constraints.

        Returns:
            A normalized PredictionResult.

        Raises:
            ModelInferenceError: If inference fails for a reason the caller
                (circuit breaker) should treat as a health signal.
        """
        raise NotImplementedError

    @abstractmethod
    async def health_check(self) -> bool:
        """Cheaply verifies this model is loaded and able to serve requests.

        Must not perform a full inference pass — this is called frequently
        by the circuit breaker and must be fast (e.g., confirm weights are
        loaded and the device is reachable, not run a real image through
        the network).

        Returns:
            True if healthy, False otherwise.
        """
        raise NotImplementedError


class Pipeline(ABC):
    """Base interface for a chain of models composed into one logical operation.

    Per Prompt 06 (1.3.A, "Model Cascading"): a lightweight detector feeding
    a heavier refiner is a `Pipeline`, not a single `AIModel` — this keeps
    each stage independently swappable and independently health-checked.
    """

    @abstractmethod
    async def run(self, request: InferenceRequest) -> PredictionResult:
        """Runs every stage of the pipeline in sequence.

        Args:
            request: The initial task input.

        Returns:
            The final stage's PredictionResult. Implementations decide how
            intermediate stage outputs feed into the next stage's payload.
        """
        raise NotImplementedError


class Evaluator(ABC):
    """Base interface for scoring a model's output against ground truth.

    Used by both the offline training/evaluation pipeline (Phase 7's actual
    training loop) and `promotion.py`'s champion/challenger comparison —
    the same evaluator implementation backs both, so "the metric we
    promoted on" and "the metric we report" can never silently diverge.
    """

    @property
    @abstractmethod
    def metric_name(self) -> str:
        """The name of the metric this evaluator computes, e.g. 'iou', 'dice', 'psnr'."""
        raise NotImplementedError

    @abstractmethod
    def score(self, prediction: Any, ground_truth: Any) -> float:
        """Computes this evaluator's metric for one prediction/ground-truth pair.

        Args:
            prediction: A single model output (shape depends on task type).
            ground_truth: The corresponding labeled ground truth.

        Returns:
            The computed metric value (higher must always mean better —
            invert loss-like metrics before returning, so promotion logic
            can assume "higher is better" universally).
        """
        raise NotImplementedError
