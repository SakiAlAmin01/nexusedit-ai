"""
Unit tests for src.core.ai_orchestrator.circuit_breaker.
"""

from datetime import timedelta

from src.core.ai_orchestrator.abstractions import (
    InferenceRequest,
    ModelMetadata,
    ModelSource,
    ModelStatus,
    TaskType,
)
from src.core.ai_orchestrator.circuit_breaker import CircuitBreaker, CircuitBreakerConfig, CircuitState
from tests.unit.ai_orchestrator.fakes import FakeAIModel


def _metadata(model_id: str) -> ModelMetadata:
    return ModelMetadata(
        model_id=model_id,
        version="1.0",
        task_type=TaskType.SEGMENTATION,
        source=ModelSource.FOUNDATION,
        architecture="test",
        weights_uri="/fake",
        status=ModelStatus.CHAMPION,
    )


def _request() -> InferenceRequest:
    return InferenceRequest(task_type=TaskType.SEGMENTATION, payload={"image": "test.png"})


async def test_healthy_primary_serves_all_requests():
    primary = FakeAIModel(_metadata("primary"), confidence=0.9)
    fallback = FakeAIModel(_metadata("fallback"))
    breaker = CircuitBreaker(primary, fallback)

    result = await breaker.predict(_request())

    assert result.model_id == "primary"
    assert breaker.state == CircuitState.CLOSED


async def test_opens_circuit_after_consecutive_failures():
    primary = FakeAIModel(_metadata("primary"), should_fail=True)
    fallback = FakeAIModel(_metadata("fallback"))
    breaker = CircuitBreaker(primary, fallback, CircuitBreakerConfig(failure_threshold=3))

    for _ in range(3):
        result = await breaker.predict(_request())
        assert result.model_id == "fallback"

    assert breaker.state == CircuitState.OPEN


async def test_opens_circuit_after_consecutive_low_confidence_predictions():
    primary = FakeAIModel(_metadata("primary"), confidence=0.1)
    fallback = FakeAIModel(_metadata("fallback"))
    breaker = CircuitBreaker(
        primary,
        fallback,
        CircuitBreakerConfig(low_confidence_threshold=0.5, low_confidence_streak_threshold=2),
    )

    await breaker.predict(_request())
    await breaker.predict(_request())

    assert breaker.state == CircuitState.OPEN


async def test_open_circuit_routes_directly_to_fallback_without_calling_primary():
    primary = FakeAIModel(_metadata("primary"), should_fail=True)
    fallback = FakeAIModel(_metadata("fallback"))
    breaker = CircuitBreaker(
        primary, fallback, CircuitBreakerConfig(failure_threshold=1, cooldown=timedelta(hours=1))
    )

    await breaker.predict(_request())  # trips the breaker
    calls_before = primary.call_count

    await breaker.predict(_request())  # should skip primary entirely

    assert primary.call_count == calls_before


async def test_half_open_recovers_to_closed_on_success():
    primary = FakeAIModel(_metadata("primary"), should_fail=True)
    fallback = FakeAIModel(_metadata("fallback"))
    breaker = CircuitBreaker(
        primary, fallback, CircuitBreakerConfig(failure_threshold=1, cooldown=timedelta(seconds=0))
    )

    await breaker.predict(_request())
    assert breaker.state == CircuitState.OPEN

    primary.should_fail = False
    primary.confidence = 0.9
    result = await breaker.predict(_request())

    assert result.model_id == "primary"
    assert breaker.state == CircuitState.CLOSED


async def test_half_open_reopens_on_repeated_failure():
    primary = FakeAIModel(_metadata("primary"), should_fail=True)
    fallback = FakeAIModel(_metadata("fallback"))
    breaker = CircuitBreaker(
        primary, fallback, CircuitBreakerConfig(failure_threshold=1, cooldown=timedelta(seconds=0))
    )

    await breaker.predict(_request())
    result = await breaker.predict(_request())

    assert result.model_id == "fallback"
    assert breaker.state == CircuitState.OPEN
