"""
Retraining schedule.

Answers "train itself automatically after time to time": this module
defines *when* a retraining job should fire. The actual daemon that stays
running and calls `should_run_now` on a timer (Celery beat, a Kubernetes
CronJob, APScheduler, ...) is a deployment choice outside this module's
concern — what belongs here, and what's genuinely testable without a
running scheduler daemon, is the pure decision logic.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass(frozen=True, slots=True)
class RetrainingSchedule:
    """Defines how often a given task's custom model should attempt retraining.

    Attributes:
        task_type: Which task this schedule applies to (as a string to
            avoid a hard dependency on `abstractions.TaskType` for callers
            that only care about scheduling).
        interval: How often to retrain, e.g. `timedelta(days=7)`.
        min_new_samples: Don't bother retraining if fewer than this many
            new quality-gated samples have accumulated since the last run —
            retraining on a handful of new samples wastes GPU time for a
            statistically meaningless challenger.
    """

    task_type: str
    interval: timedelta
    min_new_samples: int = 500


def should_run_now(
    schedule: RetrainingSchedule,
    last_run_at: datetime | None,
    new_sample_count: int,
    now: datetime | None = None,
) -> bool:
    """Decides whether a retraining job should fire right now.

    Pure function — no I/O, no scheduler dependency — so it's exhaustively
    unit-testable, and the same logic can back a cron-triggered job, a
    manually-invoked admin action, or a future event-driven trigger
    ("retrain when N new samples arrive") without duplicating the decision.

    Args:
        schedule: The retraining cadence and minimum-data threshold.
        last_run_at: When this task's training job last ran, or None if it
            has never run.
        new_sample_count: Count of new quality-gated samples accumulated
            since `last_run_at`.
        now: Current time (injectable for tests; defaults to real UTC now).

    Returns:
        True if a retraining job should be triggered now.
    """
    current_time = now or datetime.now(timezone.utc)

    if new_sample_count < schedule.min_new_samples:
        return False

    if last_run_at is None:
        return True

    return current_time - last_run_at >= schedule.interval
