"""
Circuit breaker for AI model calls.

Per Prompt 06 (1.4, "Error Resilience"): if a model fails its health check
or returns low-confidence output repeatedly, the system must autonomously
fall back to a stable baseline model — not surface the failure to the end
user, and not keep hammering a struggling model.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum

from src.core.ai_orchestrator.abstractions import AIModel, InferenceRequest, PredictionResult
from src.core.ai_orchestrator.exceptions import CircuitOpenError, ModelInferenceError
from src.logging.logger import get_logger

logger = get_logger(__name__)


class CircuitState(str, Enum):
    CLOSED = "closed"  # normal operation, calls go to the primary model
    OPEN = "open"  # primary model is failing; calls route to the fallback
    HALF_OPEN = "half_open"  # cooldown elapsed; testing the primary with one call


@dataclass
class CircuitBreakerConfig:
    """Tunable thresholds for a circuit breaker instance.

    Attributes:
        failure_threshold: Consecutive failures before opening the circuit.
        low_confidence_threshold: Predictions below this confidence count
            as failures for circuit-breaking purposes, even if inference
            itself succeeded — a model that "succeeds" but is guessing is
            exactly the failure mode this exists to catch.
        low_confidence_streak_threshold: Consecutive low-confidence
            predictions before opening the circuit (separate from
            `failure_threshold` so a few uncertain-but-not-wrong
            predictions don't trip the breaker as fast as hard failures do).
        cooldown: How long to stay OPEN before allowing one HALF_OPEN test call.
    """

    failure_threshold: int = 3
    low_confidence_threshold: float = 0.5
    low_confidence_streak_threshold: int = 5
    cooldown: timedelta = field(default_factory=lambda: timedelta(seconds=30))


class CircuitBreaker:
    """Wraps a primary `AIModel` with automatic fallback to a baseline model."""

    def __init__(
        self,
        primary: AIModel,
        fallback: AIModel,
        config: CircuitBreakerConfig | None = None,
    ) -> None:
        """Initializes the circuit breaker.

        Args:
            primary: The preferred model to serve requests (often the
                current champion, or a custom model still earning trust).
            fallback: The stable baseline model to use when `primary` is
                circuit-broken. Should itself be highly reliable — cascading
                circuit breakers are out of scope; the fallback is assumed stable.
            config: Threshold tuning; defaults are reasonable for most tasks.
        """
        self._primary = primary
        self._fallback = fallback
        self._config = config or CircuitBreakerConfig()
        self._state = CircuitState.CLOSED
        self._consecutive_failures = 0
        self._consecutive_low_confidence = 0
        self._opened_at: datetime | None = None

    @property
    def state(self) -> CircuitState:
        return self._state

    async def predict(self, request: InferenceRequest) -> PredictionResult:
        """Runs inference, transparently falling back if the primary is circuit-broken.

        Args:
            request: The inference request.

        Returns:
            A PredictionResult from either the primary or the fallback model.
        """
        if self._state == CircuitState.OPEN:
            if self._cooldown_elapsed():
                self._state = CircuitState.HALF_OPEN
                logger.info(
                    "circuit_half_open",
                    extra={"extra_fields": {"model_id": self._primary.metadata.model_id}},
                )
            else:
                return await self._call_fallback(request)

        try:
            result = await self._primary.predict(request)
        except ModelInferenceError:
            self._record_failure()
            logger.warning(
                "circuit_primary_call_failed",
                extra={"extra_fields": {"model_id": self._primary.metadata.model_id}},
            )
            return await self._call_fallback(request)

        if result.confidence < self._config.low_confidence_threshold:
            self._record_low_confidence()
        else:
            self._record_success()

        return result

    async def _call_fallback(self, request: InferenceRequest) -> PredictionResult:
        """Calls the fallback model. Raises CircuitOpenError if it also fails."""
        try:
            return await self._fallback.predict(request)
        except ModelInferenceError as exc:
            raise CircuitOpenError(self._primary.metadata.model_id) from exc

    def _record_success(self) -> None:
        self._consecutive_failures = 0
        self._consecutive_low_confidence = 0
        if self._state == CircuitState.HALF_OPEN:
            self._state = CircuitState.CLOSED
            self._opened_at = None
            logger.info(
                "circuit_closed",
                extra={"extra_fields": {"model_id": self._primary.metadata.model_id}},
            )

    def _record_failure(self) -> None:
        self._consecutive_failures += 1
        if self._state == CircuitState.HALF_OPEN or (
            self._consecutive_failures >= self._config.failure_threshold
        ):
            self._open_circuit()

    def _record_low_confidence(self) -> None:
        self._consecutive_low_confidence += 1
        self._consecutive_failures = 0
        if self._consecutive_low_confidence >= self._config.low_confidence_streak_threshold:
            self._open_circuit()

    def _open_circuit(self) -> None:
        self._state = CircuitState.OPEN
        self._opened_at = datetime.now(timezone.utc)
        logger.warning(
            "circuit_opened",
            extra={
                "extra_fields": {
                    "model_id": self._primary.metadata.model_id,
                    "fallback_model_id": self._fallback.metadata.model_id,
                }
            },
        )

    def _cooldown_elapsed(self) -> bool:
        if self._opened_at is None:
            return True
        return datetime.now(timezone.utc) - self._opened_at >= self._config.cooldown
