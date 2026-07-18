"""
Unit tests for src.core.ai_orchestrator.warm_pool.
"""

from src.core.ai_orchestrator.warm_pool import ModelResidencyManager, ResidencyPolicy


def test_model_with_no_calls_is_not_hot():
    manager = ModelResidencyManager()

    assert manager.is_hot("never-called@1.0") is False


def test_model_becomes_hot_after_enough_calls_within_the_window():
    policy = ResidencyPolicy(hot_threshold_calls=3, window_seconds=60)
    manager = ModelResidencyManager(policy)
    now = 1000.0

    for i in range(3):
        manager.record_invocation("popular@1.0", now=now + i)

    assert manager.is_hot("popular@1.0", now=now + 3) is True


def test_model_below_threshold_is_not_hot():
    policy = ResidencyPolicy(hot_threshold_calls=5, window_seconds=60)
    manager = ModelResidencyManager(policy)
    now = 1000.0

    for i in range(3):
        manager.record_invocation("occasional@1.0", now=now + i)

    assert manager.is_hot("occasional@1.0", now=now + 3) is False


def test_calls_outside_the_window_do_not_count_toward_hot_status():
    policy = ResidencyPolicy(hot_threshold_calls=3, window_seconds=60, retention_seconds=3600)
    manager = ModelResidencyManager(policy)

    # 3 calls, but a long time ago -- outside the 60s window by the time we check
    for i in range(3):
        manager.record_invocation("stale@1.0", now=1000.0 + i)

    assert manager.is_hot("stale@1.0", now=1000.0 + 120) is False


def test_hot_models_and_cold_models_partition_correctly():
    policy = ResidencyPolicy(hot_threshold_calls=2, window_seconds=60)
    manager = ModelResidencyManager(policy)
    now = 1000.0

    manager.record_invocation("hot@1.0", now=now)
    manager.record_invocation("hot@1.0", now=now + 1)
    manager.record_invocation("cold@1.0", now=now)

    assert manager.hot_models(now=now + 2) == ["hot@1.0"]
    assert manager.cold_models(now=now + 2) == ["cold@1.0"]


def test_prune_keeps_usage_window_from_growing_unbounded():
    policy = ResidencyPolicy(hot_threshold_calls=1, window_seconds=10, retention_seconds=20)
    manager = ModelResidencyManager(policy)

    manager.record_invocation("x@1.0", now=0.0)
    manager.record_invocation("x@1.0", now=50.0)  # far beyond retention_seconds from the first call

    window = manager._usage["x@1.0"]  # noqa: SLF001 -- internal check for pruning behavior
    assert len(window.call_timestamps) == 1  # the first (now-stale) timestamp was pruned
