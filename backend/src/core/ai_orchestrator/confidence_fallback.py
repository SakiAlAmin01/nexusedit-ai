"""
Confidence-Based Fallback Controller.

Per Prompt 06 Part 2 (2.2.C): "If the primary model's confidence score
falls below a pre-defined threshold, the Orchestrator must autonomously
re-route THE TASK to the secondary model" -- this is a per-request
decision, distinct from `circuit_breaker.py`'s CircuitBreaker, which trips
only after a *streak* of failures/low-confidence results (a systemic
health signal, not a single-request one). Both exist because they answer
different questions:

- CircuitBreaker: "has this model been unreliable lately?" (stateful,
  protects future requests once a pattern emerges)
- ConfidenceFallbackController: "was *this* specific result good enough?"
  (stateless per call, protects the current request immediately)

A production deployment typically wants both: wrap a
ConfidenceFallbackController's primary/fallback pair inside a
CircuitBreaker (or vice versa) so a single bad result gets an immediate
retry AND a sustained pattern of bad results still trips the breaker for
subsequent requests. See the module README for the recommended composition.
"""

from dataclasses import dataclass

from src.core.ai_orchestrator.abstractions import AIModel, InferenceRequest, PredictionResult
from src.core.ai_orchestrator.exceptions import ModelInferenceError
from src.logging.logger import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class ConfidenceFallbackConfig:
    """Attributes:
    min_confidence: Results below this trigger an immediate fallback retry
        for this request. Prompt 06 2.2.C's example value is 0.75.
    """

    min_confidence: float = 0.75


class ConfidenceFallbackController:
    """Wraps a primary model with an immediate, per-request fallback on low confidence."""

    def __init__(
        self,
        primary: AIModel,
        fallback: AIModel,
        config: ConfidenceFallbackConfig | None = None,
    ) -> None:
        self._primary = primary
        self._fallback = fallback
        self._config = config or ConfidenceFallbackConfig()

    async def predict(self, request: InferenceRequest) -> PredictionResult:
        """Runs the primary model; if its confidence is too low, immediately retries via fallback.

        Args:
            request: The inference request.

        Returns:
            The primary's result if confident enough, otherwise the
            fallback's result -- for *this specific request*, regardless
            of whether prior requests were fine.

        Raises:
            ModelInferenceError: If the primary raises outright (a hard
                failure, not a low-confidence result) and the fallback also fails.
        """
        try:
            primary_result = await self._primary.predict(request)
        except ModelInferenceError:
            logger.warning(
                "confidence_fallback_primary_error",
                extra={"extra_fields": {"model_id": self._primary.metadata.model_id}},
            )
            return await self._fallback.predict(request)

        if primary_result.confidence < self._config.min_confidence:
            logger.info(
                "confidence_fallback_triggered",
                extra={
                    "extra_fields": {
                        "model_id": self._primary.metadata.model_id,
                        "confidence": primary_result.confidence,
                        "threshold": self._config.min_confidence,
                    }
                },
            )
            return await self._fallback.predict(request)

        return primary_result
