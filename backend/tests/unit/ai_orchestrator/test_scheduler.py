"""
Unit tests for src.core.ai_orchestrator.scheduler.
"""

from datetime import datetime, timedelta, timezone

from src.core.ai_orchestrator.scheduler import RetrainingSchedule, should_run_now

NOW = datetime(2026, 7, 6, 12, 0, tzinfo=timezone.utc)


def test_never_run_before_returns_true_when_data_threshold_met():
    schedule = RetrainingSchedule(task_type="segmentation", interval=timedelta(days=7), min_new_samples=100)

    assert should_run_now(schedule, last_run_at=None, new_sample_count=150, now=NOW) is True


def test_never_run_before_returns_false_when_data_threshold_not_met():
    schedule = RetrainingSchedule(task_type="segmentation", interval=timedelta(days=7), min_new_samples=100)

    assert should_run_now(schedule, last_run_at=None, new_sample_count=50, now=NOW) is False


def test_returns_false_when_interval_has_not_elapsed():
    schedule = RetrainingSchedule(task_type="segmentation", interval=timedelta(days=7), min_new_samples=100)
    last_run = NOW - timedelta(days=3)

    assert should_run_now(schedule, last_run_at=last_run, new_sample_count=200, now=NOW) is False


def test_returns_true_when_interval_has_elapsed_and_data_sufficient():
    schedule = RetrainingSchedule(task_type="segmentation", interval=timedelta(days=7), min_new_samples=100)
    last_run = NOW - timedelta(days=8)

    assert should_run_now(schedule, last_run_at=last_run, new_sample_count=200, now=NOW) is True


def test_returns_false_when_interval_elapsed_but_insufficient_new_data():
    """Retraining on stale/insufficient data would waste GPU time on a meaningless challenger."""
    schedule = RetrainingSchedule(task_type="segmentation", interval=timedelta(days=7), min_new_samples=500)
    last_run = NOW - timedelta(days=30)

    assert should_run_now(schedule, last_run_at=last_run, new_sample_count=10, now=NOW) is False


def test_exact_interval_boundary_triggers_run():
    schedule = RetrainingSchedule(task_type="segmentation", interval=timedelta(days=7), min_new_samples=100)
    last_run = NOW - timedelta(days=7)

    assert should_run_now(schedule, last_run_at=last_run, new_sample_count=100, now=NOW) is True
