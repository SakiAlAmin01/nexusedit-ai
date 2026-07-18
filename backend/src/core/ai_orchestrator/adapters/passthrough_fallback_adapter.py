"""
Passthrough fallback adapter.

A circuit breaker needs a fallback model to route to when the primary is
struggling (Prompt 06, 1.4, "Error Resilience"). For tasks where only one
real foundation model is registered (e.g. background removal has RMBG-2.0
but no second production-grade alternative yet), there's no equally-capable
model to fall back to. This adapter is the honest alternative to pretending
one exists: it returns the original input unchanged with confidence 0.0,
making the degraded state explicit to the caller (and to monitoring, via
`PredictionResult.confidence`) rather than silently returning a low-quality
"processed" result.
"""

from src.core.ai_orchestrator.abstractions import (
    AIModel,
    InferenceRequest,
    ModelMetadata,
    ModelSource,
    ModelStatus,
    PredictionResult,
    TaskType,
)


def build_passthrough_metadata(task_type: TaskType) -> ModelMetadata:
    """Builds registry metadata for a passthrough fallback for a given task.

    Args:
        task_type: Which task this fallback instance serves.

    Returns:
        ModelMetadata describing this fallback, always `status=EXPERIMENTAL`
        since it must never be selectable as a champion by the router's
        normal champion-lookup path -- it's only ever reached via an
        explicit circuit breaker registration.
    """
    return ModelMetadata(
        model_id=f"passthrough-fallback-{task_type.value}",
        version="1.0",
        task_type=task_type,
        source=ModelSource.CUSTOM,
        architecture="passthrough (no-op)",
        weights_uri="",
        license="internal",
        status=ModelStatus.EXPERIMENTAL,
    )


class PassthroughFallbackAdapter(AIModel):
    """Returns the original input unchanged, at zero confidence.

    Expected `InferenceRequest.payload`: {"image_uri": str, ...} -- any
    payload with an `image_uri` key; other keys are ignored.
    """

    def __init__(self, metadata: ModelMetadata) -> None:
        self._metadata = metadata

    @property
    def metadata(self) -> ModelMetadata:
        return self._metadata

    async def predict(self, request: InferenceRequest) -> PredictionResult:
        return PredictionResult(
            output={"image_uri": request.payload.get("image_uri"), "degraded": True},
            confidence=0.0,
            latency_ms=0.0,
            model_id=self._metadata.model_id,
            model_version=self._metadata.version,
        )

    async def health_check(self) -> bool:
        # A no-op has no way to be unhealthy -- always available as a last resort.
        return True
