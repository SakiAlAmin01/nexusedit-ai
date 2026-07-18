"""
Fakes for AI orchestrator unit tests.

No real model, no torch, no GPU needed to test routing, circuit breaking,
and promotion logic -- these fakes let that logic be exercised exhaustively
and fast.
"""

from src.core.ai_orchestrator.abstractions import (
    AIModel,
    Evaluator,
    InferenceRequest,
    ModelMetadata,
    PredictionResult,
)
from src.core.ai_orchestrator.exceptions import ModelInferenceError


class FakeAIModel(AIModel):
    """A configurable fake model: returns a fixed confidence, or raises on demand."""

    def __init__(
        self,
        metadata: ModelMetadata,
        confidence: float = 0.9,
        should_fail: bool = False,
        healthy: bool = True,
    ) -> None:
        self._metadata = metadata
        self.confidence = confidence
        self.should_fail = should_fail
        self.healthy = healthy
        self.call_count = 0

    @property
    def metadata(self) -> ModelMetadata:
        return self._metadata

    async def predict(self, request: InferenceRequest) -> PredictionResult:
        self.call_count += 1
        if self.should_fail:
            raise ModelInferenceError(self._metadata.model_id, "simulated failure")
        return PredictionResult(
            output={"echo": request.payload},
            confidence=self.confidence,
            latency_ms=1.0,
            model_id=self._metadata.model_id,
            model_version=self._metadata.version,
        )

    async def health_check(self) -> bool:
        return self.healthy


class FakeEvaluator(Evaluator):
    """A trivial evaluator for promotion-logic tests; the metric itself doesn't matter."""

    @property
    def metric_name(self) -> str:
        return "fake_metric"

    def score(self, prediction, ground_truth) -> float:  # noqa: ANN001
        return 1.0 if prediction == ground_truth else 0.0
