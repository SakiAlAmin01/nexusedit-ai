"""
Unit tests for src.core.ai_orchestrator.decision_engine.
"""

import pytest

from src.core.ai_orchestrator.abstractions import TaskType
from src.core.ai_orchestrator.decision_engine import (
    DecisionEngine,
    GpuLoadSnapshot,
    PolicyRegistry,
    RoutingPreference,
)
from src.core.ai_orchestrator.exceptions import ModelNotFoundError
from src.core.ai_orchestrator.registry import ModelRegistry


def test_decide_raises_when_no_candidates_supplied():
    engine = DecisionEngine(ModelRegistry(), PolicyRegistry())

    with pytest.raises(ModelNotFoundError):
        engine.decide(TaskType.SEGMENTATION, [])


def test_latency_first_prefers_the_faster_model():
    engine = DecisionEngine(ModelRegistry(), PolicyRegistry())
    engine.record_outcome("fast-model@1.0", succeeded=True, latency_ms=50)
    engine.record_outcome("slow-model@1.0", succeeded=True, latency_ms=1500)

    decision = engine.decide(
        TaskType.SEGMENTATION,
        ["fast-model@1.0", "slow-model@1.0"],
        preference=RoutingPreference.LATENCY_FIRST,
    )

    assert decision.registry_key == "fast-model@1.0"
    assert "fast-model@1.0" in decision.rationale


def test_quality_first_prefers_higher_success_rate_over_speed():
    engine = DecisionEngine(ModelRegistry(), PolicyRegistry())
    # Reliable but slower model
    for _ in range(10):
        engine.record_outcome("reliable@1.0", succeeded=True, latency_ms=1000)
    # Fast but unreliable model
    for _ in range(3):
        engine.record_outcome("flaky@1.0", succeeded=True, latency_ms=50)
    for _ in range(7):
        engine.record_outcome("flaky@1.0", succeeded=False)

    decision = engine.decide(
        TaskType.SEGMENTATION, ["reliable@1.0", "flaky@1.0"], preference=RoutingPreference.QUALITY_FIRST
    )

    assert decision.registry_key == "reliable@1.0"


def test_cost_optimized_prefers_cheaper_model_when_gpu_congested():
    policy = PolicyRegistry()
    policy._cost_weights = {"expensive@1.0": 5.0, "cheap@1.0": 1.0}  # noqa: SLF001 -- test setup shortcut
    engine = DecisionEngine(ModelRegistry(), policy)

    congested = GpuLoadSnapshot(utilization_percent=95.0)
    decision = engine.decide(
        TaskType.SEGMENTATION,
        ["expensive@1.0", "cheap@1.0"],
        preference=RoutingPreference.COST_OPTIMIZED,
        gpu_load=congested,
    )

    assert decision.registry_key == "cheap@1.0"


def test_cost_optimized_does_not_sacrifice_quality_when_gpu_not_congested():
    policy = PolicyRegistry()
    policy._cost_weights = {"expensive@1.0": 5.0, "cheap@1.0": 1.0}  # noqa: SLF001
    engine = DecisionEngine(ModelRegistry(), policy)
    # expensive model is much more reliable
    for _ in range(10):
        engine.record_outcome("expensive@1.0", succeeded=True, latency_ms=500)
    for _ in range(5):
        engine.record_outcome("cheap@1.0", succeeded=False)
    for _ in range(5):
        engine.record_outcome("cheap@1.0", succeeded=True, latency_ms=500)

    uncongested = GpuLoadSnapshot(utilization_percent=10.0)
    decision = engine.decide(
        TaskType.SEGMENTATION,
        ["expensive@1.0", "cheap@1.0"],
        preference=RoutingPreference.COST_OPTIMIZED,
        gpu_load=uncongested,
    )

    assert decision.registry_key == "expensive@1.0"


def test_new_model_with_no_history_is_not_penalized_as_unreliable():
    """An untested model gets an optimistic 1.0 success rate, not 0."""
    engine = DecisionEngine(ModelRegistry(), PolicyRegistry())
    stats = engine.stats_for("brand-new-model@1.0")

    assert stats.success_rate == 1.0
    assert stats.total_requests == 0


def test_policy_registry_loads_task_defaults_and_cost_weights(tmp_path):
    config_file = tmp_path / "policy.yaml"
    config_file.write_text(
        """
task_defaults:
  - task_type: background_removal
    default_preference: quality_first
cost_weights:
  - registry_key: "model-x@1.0"
    weight: 2.5
"""
    )
    policy = PolicyRegistry()
    policy.load_from_yaml(config_file)

    assert policy.default_preference_for(TaskType.BACKGROUND_REMOVAL) == RoutingPreference.QUALITY_FIRST
    assert policy.default_preference_for(TaskType.UPSCALING) == RoutingPreference.BALANCED  # unset -> default
    assert policy.cost_weight_for("model-x@1.0") == 2.5
    assert policy.cost_weight_for("unknown-model@1.0") == 1.0  # unset -> neutral
