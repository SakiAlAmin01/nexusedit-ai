"""
Unit tests for src.core.ai_orchestrator.router.
"""

import pytest

from src.core.ai_orchestrator.abstractions import (
    InferenceRequest,
    ModelMetadata,
    ModelSource,
    ModelStatus,
    TaskType,
)
from src.core.ai_orchestrator.circuit_breaker import CircuitBreaker
from src.core.ai_orchestrator.exceptions import ModelNotFoundError
from src.core.ai_orchestrator.registry import ModelRegistry
from src.core.ai_orchestrator.router import CascadePipeline, CascadeStage, InferenceRouter
from tests.unit.ai_orchestrator.fakes import FakeAIModel


def _metadata(model_id: str, status=ModelStatus.CHAMPION) -> ModelMetadata:
    return ModelMetadata(
        model_id=model_id,
        version="1.0",
        task_type=TaskType.SEGMENTATION,
        source=ModelSource.FOUNDATION,
        architecture="test",
        weights_uri="/fake",
        status=status,
    )


def _request() -> InferenceRequest:
    return InferenceRequest(task_type=TaskType.SEGMENTATION, payload={})


async def test_router_uses_champion_when_no_special_strategy_registered():
    registry = ModelRegistry()
    meta = _metadata("champ")
    registry.register_metadata(meta)
    registry.register_adapter(meta.registry_key, FakeAIModel(meta))
    router = InferenceRouter(registry)

    result = await router.route(_request())

    assert result.model_id == "champ"


async def test_cascade_stops_early_on_confident_first_stage():
    registry = ModelRegistry()
    light_meta = _metadata("light")
    heavy_meta = _metadata("heavy")
    registry.register_metadata(light_meta)
    registry.register_metadata(heavy_meta)
    light_adapter = FakeAIModel(light_meta, confidence=0.95)
    heavy_adapter = FakeAIModel(heavy_meta, confidence=0.99)
    registry.register_adapter(light_meta.registry_key, light_adapter)
    registry.register_adapter(heavy_meta.registry_key, heavy_adapter)

    cascade = CascadePipeline(
        registry,
        [
            CascadeStage(light_meta.registry_key, min_confidence_to_stop=0.9),
            CascadeStage(heavy_meta.registry_key),
        ],
    )
    router = InferenceRouter(registry)
    router.register_cascade(TaskType.SEGMENTATION, cascade)

    result = await router.route(_request())

    assert result.model_id == "light"
    assert heavy_adapter.call_count == 0


async def test_cascade_escalates_when_first_stage_is_not_confident():
    registry = ModelRegistry()
    light_meta = _metadata("light")
    heavy_meta = _metadata("heavy")
    registry.register_metadata(light_meta)
    registry.register_metadata(heavy_meta)
    registry.register_adapter(light_meta.registry_key, FakeAIModel(light_meta, confidence=0.4))
    registry.register_adapter(heavy_meta.registry_key, FakeAIModel(heavy_meta, confidence=0.95))

    cascade = CascadePipeline(
        registry,
        [
            CascadeStage(light_meta.registry_key, min_confidence_to_stop=0.9),
            CascadeStage(heavy_meta.registry_key),
        ],
    )
    router = InferenceRouter(registry)
    router.register_cascade(TaskType.SEGMENTATION, cascade)

    result = await router.route(_request())

    assert result.model_id == "heavy"


async def test_router_uses_circuit_breaker_strategy_when_registered():
    registry = ModelRegistry()
    primary_meta = _metadata("primary")
    fallback_meta = _metadata("fallback")
    registry.register_metadata(primary_meta)
    registry.register_metadata(fallback_meta)
    breaker = CircuitBreaker(
        FakeAIModel(primary_meta, confidence=0.9), FakeAIModel(fallback_meta, confidence=0.9)
    )
    router = InferenceRouter(registry)
    router.register_circuit_breaker(TaskType.SEGMENTATION, breaker)

    result = await router.route(_request())

    assert result.model_id == "primary"


def test_explain_routing_reports_direct_champion_strategy():
    registry = ModelRegistry()
    meta = _metadata("champ")
    registry.register_metadata(meta)
    router = InferenceRouter(registry)

    explanation = router.explain_routing(TaskType.SEGMENTATION)

    assert explanation["strategy"] == "direct_champion"
    assert explanation["model"] == "champ@1.0"


async def test_route_with_policy_selects_via_decision_engine():
    from src.core.ai_orchestrator.decision_engine import DecisionEngine, PolicyRegistry, RoutingPreference

    registry = ModelRegistry()
    fast_meta = _metadata("fast")
    slow_meta = _metadata("slow")
    registry.register_metadata(fast_meta)
    registry.register_metadata(slow_meta)
    registry.register_adapter(fast_meta.registry_key, FakeAIModel(fast_meta, confidence=0.9))
    registry.register_adapter(slow_meta.registry_key, FakeAIModel(slow_meta, confidence=0.9))

    engine = DecisionEngine(registry, PolicyRegistry())
    engine.record_outcome(fast_meta.registry_key, succeeded=True, latency_ms=50)
    engine.record_outcome(slow_meta.registry_key, succeeded=True, latency_ms=1800)

    router = InferenceRouter(registry, decision_engine=engine)
    router.register_policy_candidates(TaskType.SEGMENTATION, [fast_meta.registry_key, slow_meta.registry_key])

    result = await router.route_with_policy(_request(), preference=RoutingPreference.LATENCY_FIRST)

    assert result.model_id == "fast"


async def test_route_with_policy_raises_without_a_decision_engine():
    registry = ModelRegistry()
    router = InferenceRouter(registry)  # no decision_engine supplied

    with pytest.raises(ModelNotFoundError):
        await router.route_with_policy(_request())


async def test_route_with_policy_raises_without_registered_candidates():
    from src.core.ai_orchestrator.decision_engine import DecisionEngine, PolicyRegistry

    registry = ModelRegistry()
    engine = DecisionEngine(registry, PolicyRegistry())
    router = InferenceRouter(registry, decision_engine=engine)

    with pytest.raises(ModelNotFoundError):
        await router.route_with_policy(_request())


async def test_route_with_policy_records_residency():
    from src.core.ai_orchestrator.decision_engine import DecisionEngine, PolicyRegistry
    from src.core.ai_orchestrator.warm_pool import ModelResidencyManager

    registry = ModelRegistry()
    meta = _metadata("only-candidate")
    registry.register_metadata(meta)
    registry.register_adapter(meta.registry_key, FakeAIModel(meta, confidence=0.9))

    engine = DecisionEngine(registry, PolicyRegistry())
    residency = ModelResidencyManager()
    router = InferenceRouter(registry, decision_engine=engine, residency_manager=residency)
    router.register_policy_candidates(TaskType.SEGMENTATION, [meta.registry_key])

    await router.route_with_policy(_request())

    assert meta.registry_key in residency._usage  # noqa: SLF001
