"""
Unit tests for src.core.ai_orchestrator.confidence_fallback.
"""

from src.core.ai_orchestrator.abstractions import InferenceRequest, ModelMetadata, ModelSource, ModelStatus, TaskType
from src.core.ai_orchestrator.confidence_fallback import ConfidenceFallbackConfig, ConfidenceFallbackController
from tests.unit.ai_orchestrator.fakes import FakeAIModel


def _meta(model_id: str) -> ModelMetadata:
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
    return InferenceRequest(task_type=TaskType.SEGMENTATION, payload={})


async def test_high_confidence_result_is_returned_directly_without_calling_fallback():
    primary = FakeAIModel(_meta("primary"), confidence=0.95)
    fallback = FakeAIModel(_meta("fallback"), confidence=0.9)
    controller = ConfidenceFallbackController(primary, fallback)

    result = await controller.predict(_request())

    assert result.model_id == "primary"
    assert fallback.call_count == 0


async def test_low_confidence_result_immediately_triggers_fallback_for_this_request():
    """This is the key behavior distinguishing this from CircuitBreaker: ONE
    low-confidence result reroutes THIS request, no streak required."""
    primary = FakeAIModel(_meta("primary"), confidence=0.3)
    fallback = FakeAIModel(_meta("fallback"), confidence=0.9)
    controller = ConfidenceFallbackController(primary, fallback, ConfidenceFallbackConfig(min_confidence=0.75))

    result = await controller.predict(_request())

    assert result.model_id == "fallback"
    assert primary.call_count == 1  # primary was tried first, just wasn't confident enough


async def test_subsequent_high_confidence_result_does_not_use_fallback_after_a_prior_low_confidence_one():
    """Confirms this really is per-request, not stateful like the circuit breaker."""
    primary = FakeAIModel(_meta("primary"), confidence=0.3)
    fallback = FakeAIModel(_meta("fallback"), confidence=0.9)
    controller = ConfidenceFallbackController(primary, fallback, ConfidenceFallbackConfig(min_confidence=0.75))

    await controller.predict(_request())  # low confidence -> fallback used
    primary.confidence = 0.95  # primary recovers
    second_result = await controller.predict(_request())

    assert second_result.model_id == "primary"


async def test_primary_hard_failure_also_falls_back():
    primary = FakeAIModel(_meta("primary"), should_fail=True)
    fallback = FakeAIModel(_meta("fallback"), confidence=0.9)
    controller = ConfidenceFallbackController(primary, fallback)

    result = await controller.predict(_request())

    assert result.model_id == "fallback"
