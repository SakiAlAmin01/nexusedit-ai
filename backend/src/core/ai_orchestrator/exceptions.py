"""
AI orchestrator exceptions.
"""

from src.exceptions.base import DependencyUnavailableError, NexusEditError, ValidationError


class ModelNotFoundError(NexusEditError):
    """Raised when the registry has no model matching the requested criteria."""

    code = "AI_MODEL_NOT_FOUND"
    status_code = 404

    def __init__(self, detail: str) -> None:
        super().__init__(f"No suitable AI model found: {detail}")


class ModelHealthCheckFailedError(DependencyUnavailableError):
    """Raised when a model fails its health check and has no viable fallback."""

    code = "AI_MODEL_UNHEALTHY"

    def __init__(self, model_id: str) -> None:
        super().__init__(f"AI model '{model_id}' failed its health check and no fallback is configured.")


class ModelInferenceError(NexusEditError):
    """Raised by an adapter when inference itself fails (not a health/config issue)."""

    code = "AI_INFERENCE_FAILED"
    status_code = 502

    def __init__(self, model_id: str, reason: str) -> None:
        super().__init__(f"Inference failed on model '{model_id}': {reason}")


class ResourceExhaustionError(ModelInferenceError):
    """Raised when inference fails due to resource exhaustion (e.g. CUDA OOM).

    A subclass of `ModelInferenceError` (so existing `except ModelInferenceError`
    handlers, like the circuit breaker's, still catch it), but distinguished
    per Prompt 06 Part 2 (2.4, "Error Handling... CUDA OOM error") so
    telemetry and the Decision Engine's historical stats can eventually
    treat "this model ran out of memory" differently from "this model's
    code has a bug" -- e.g., preferring a smaller/lighter model next time
    specifically after OOM, rather than just recording a generic failure.
    """

    code = "AI_RESOURCE_EXHAUSTED"

    def __init__(self, model_id: str, reason: str = "resource exhausted (e.g. GPU out of memory)") -> None:
        super().__init__(model_id, reason)


class CircuitOpenError(DependencyUnavailableError):
    """Raised when a circuit breaker rejects a call because its circuit is open."""

    code = "AI_CIRCUIT_OPEN"

    def __init__(self, model_id: str) -> None:
        super().__init__(
            f"Model '{model_id}' is temporarily circuit-broken due to repeated failures "
            "or low-confidence output; requests are being routed to its fallback."
        )


class PromotionCriteriaNotMetError(ValidationError):
    """Raised when a challenger model does not meet the bar to be promoted."""

    code = "AI_PROMOTION_CRITERIA_NOT_MET"

    def __init__(self, reason: str) -> None:
        super().__init__(f"Challenger was not promoted: {reason}")


class DatasetQualityGateError(ValidationError):
    """Raised when incoming training data fails the automated quality gate."""

    code = "AI_DATASET_QUALITY_GATE_FAILED"

    def __init__(self, reason: str) -> None:
        super().__init__(f"Dataset failed the quality gate: {reason}")
