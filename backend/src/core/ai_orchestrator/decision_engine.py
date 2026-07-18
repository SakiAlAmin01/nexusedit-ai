"""
The AI Decision Engine.

Per Prompt 06 Part 2 (2.3): dynamic model selection driven by a
configurable Inference Policy rather than hard-coded logic -- current GPU
load, historical success rate, and user preference (fast vs. HQ mode) all
factor into which registered model actually serves a request. Every
decision is logged with its rationale (2.3, "Telemetry & Feedback Loop").
"""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import yaml

from src.core.ai_orchestrator.abstractions import TaskType
from src.core.ai_orchestrator.exceptions import ModelNotFoundError
from src.core.ai_orchestrator.registry import ModelRegistry
from src.logging.logger import get_logger

logger = get_logger(__name__)


class RoutingPreference(str, Enum):
    """User- or system-selected routing intent, per Prompt 06 2.2.A / 2.3."""

    LATENCY_FIRST = "latency_first"  # "Fast mode" -- smallest/fastest model
    QUALITY_FIRST = "quality_first"  # "HQ mode" -- highest-fidelity model, cost secondary
    COST_OPTIMIZED = "cost_optimized"  # prefer cheaper models under GPU congestion
    BALANCED = "balanced"  # default: weigh all factors evenly


@dataclass
class ModelPerformanceStats:
    """Rolling performance stats for one registered model, used by the Decision Engine.

    A real production deployment would back this with a time-windowed
    store (e.g., Redis counters with TTLs) so old data ages out; this
    in-memory version is the same interface with the simplest possible
    backing store, swappable later without changing `DecisionEngine`.
    """

    success_count: int = 0
    failure_count: int = 0
    total_latency_ms: float = 0.0

    @property
    def total_requests(self) -> int:
        return self.success_count + self.failure_count

    @property
    def success_rate(self) -> float:
        """Historical success rate in [0, 1]. Optimistic 1.0 with zero data
        (an untested model isn't assumed bad -- it just hasn't been tried)."""
        if self.total_requests == 0:
            return 1.0
        return self.success_count / self.total_requests

    @property
    def average_latency_ms(self) -> float:
        if self.success_count == 0:
            return 0.0
        return self.total_latency_ms / self.success_count

    def record_success(self, latency_ms: float) -> None:
        self.success_count += 1
        self.total_latency_ms += latency_ms

    def record_failure(self) -> None:
        self.failure_count += 1


@dataclass(frozen=True, slots=True)
class GpuLoadSnapshot:
    """Current GPU congestion signal used for cost-optimized routing.

    Attributes:
        utilization_percent: 0-100. Populated by whatever monitors the GPU
            worker pool (Prometheus scrape of `nvidia-smi`-derived metrics,
            once Phase 7 has real GPU processes to monitor). Defaults to 0
            (no congestion) so cost-optimized routing degrades gracefully
            to quality-first behavior in any environment without real GPU
            telemetry wired up yet, including this one.
    """

    utilization_percent: float = 0.0

    @property
    def is_congested(self) -> bool:
        return self.utilization_percent >= 85.0


@dataclass(frozen=True, slots=True)
class RoutingCandidate:
    """One model under consideration, per Prompt 06 2.3's routing factors."""

    registry_key: str
    stats: ModelPerformanceStats
    estimated_cost_weight: float  # relative cost, e.g. GPU-seconds per call; higher = pricier


@dataclass(frozen=True, slots=True)
class RoutingDecision:
    """The Decision Engine's output: which model, and why.

    Attributes:
        registry_key: The selected model.
        preference: Which RoutingPreference drove this decision.
        rationale: Human-readable explanation, logged for post-hoc analysis
            ("why did the system pick Model A over Model B") per 2.3.
        candidates_considered: Every candidate's key, for audit purposes.
    """

    registry_key: str
    preference: RoutingPreference
    rationale: str
    candidates_considered: list[str]


class PolicyRegistry:
    """Loads per-task routing policy from YAML -- Prompt 06 2.4's Policy Registry.

    Adding a new model to a task's candidate pool, or changing which
    preference a task defaults to, is a config change here, never a
    Decision Engine code change -- the same Configurability principle as
    `ModelRegistry.load_from_yaml`.
    """

    def __init__(self) -> None:
        self._default_preference: dict[TaskType, RoutingPreference] = {}
        self._cost_weights: dict[str, float] = {}

    def load_from_yaml(self, config_path: str | Path) -> None:
        """Loads policy configuration from a YAML file.

        Args:
            config_path: Path to the policy registry YAML file.
        """
        with open(config_path) as f:
            raw = yaml.safe_load(f) or {}

        for entry in raw.get("task_defaults", []):
            task = TaskType(entry["task_type"])
            self._default_preference[task] = RoutingPreference(entry["default_preference"])

        for entry in raw.get("cost_weights", []):
            self._cost_weights[entry["registry_key"]] = float(entry["weight"])

    def default_preference_for(self, task_type: TaskType) -> RoutingPreference:
        """Returns the configured default preference for a task, or BALANCED."""
        return self._default_preference.get(task_type, RoutingPreference.BALANCED)

    def cost_weight_for(self, registry_key: str) -> float:
        """Returns the configured relative cost weight for a model, or 1.0 (neutral)."""
        return self._cost_weights.get(registry_key, 1.0)


class DecisionEngine:
    """Scores and selects the best model for a task given the active routing preference.

    Deliberately separate from `InferenceRouter`: the Router's job is
    *mechanics* (invoke a cascade/breaker/champion); the Decision Engine's
    job is *judgment* (which candidate is actually best right now). The
    Router calls this when it needs a policy-driven choice rather than a
    fixed champion lookup -- see `router.py`'s `route_with_policy`.
    """

    def __init__(self, registry: ModelRegistry, policy_registry: PolicyRegistry) -> None:
        self._registry = registry
        self._policy_registry = policy_registry
        self._stats: dict[str, ModelPerformanceStats] = {}

    def stats_for(self, registry_key: str) -> ModelPerformanceStats:
        """Returns (creating if needed) the performance stats tracked for a model."""
        if registry_key not in self._stats:
            self._stats[registry_key] = ModelPerformanceStats()
        return self._stats[registry_key]

    def record_outcome(self, registry_key: str, *, succeeded: bool, latency_ms: float = 0.0) -> None:
        """Feeds a completed request's outcome back into the model's rolling stats.

        Called by the Router after every real invocation -- this is the
        Feedback Loop half of 2.3's Telemetry & Feedback Loop requirement.
        """
        stats = self.stats_for(registry_key)
        if succeeded:
            stats.record_success(latency_ms)
        else:
            stats.record_failure()

    def decide(
        self,
        task_type: TaskType,
        candidate_keys: list[str],
        *,
        preference: RoutingPreference | None = None,
        gpu_load: GpuLoadSnapshot | None = None,
    ) -> RoutingDecision:
        """Selects the best candidate model for a task.

        Args:
            task_type: The task being routed.
            candidate_keys: Registry keys eligible for selection (typically
                the task's champion plus any registered challengers/alternatives).
            preference: Explicit routing preference (e.g. from a user's
                "Fast mode" toggle). Falls back to the policy registry's
                configured default for this task, then to BALANCED.
            gpu_load: Current GPU congestion snapshot. Defaults to
                uncongested if not supplied.

        Returns:
            The chosen model plus a logged rationale.

        Raises:
            ModelNotFoundError: If `candidate_keys` is empty.
        """
        if not candidate_keys:
            raise ModelNotFoundError(f"no candidates supplied for task '{task_type.value}'")

        effective_preference = preference or self._policy_registry.default_preference_for(task_type)
        load = gpu_load or GpuLoadSnapshot()

        candidates = [
            RoutingCandidate(
                registry_key=key,
                stats=self.stats_for(key),
                estimated_cost_weight=self._policy_registry.cost_weight_for(key),
            )
            for key in candidate_keys
        ]

        scored = [
            (candidate, self._score(candidate, effective_preference, load)) for candidate in candidates
        ]
        best_candidate, best_score = max(scored, key=lambda pair: pair[1])

        rationale = self._build_rationale(best_candidate, effective_preference, load, scored)
        logger.info(
            "routing_decision",
            extra={
                "extra_fields": {
                    "task_type": task_type.value,
                    "selected": best_candidate.registry_key,
                    "preference": effective_preference.value,
                    "gpu_utilization_percent": load.utilization_percent,
                    "rationale": rationale,
                }
            },
        )

        return RoutingDecision(
            registry_key=best_candidate.registry_key,
            preference=effective_preference,
            rationale=rationale,
            candidates_considered=candidate_keys,
        )

    def _score(
        self, candidate: RoutingCandidate, preference: RoutingPreference, load: GpuLoadSnapshot
    ) -> float:
        """Computes a single comparable score for one candidate under one preference.

        Higher is always better. Each preference weighs the same three
        underlying signals (success rate, latency, cost) differently
        rather than using entirely different formulas, so switching
        preference for the same candidate set gives an explainable,
        continuous change in outcome rather than a discontinuous jump.
        """
        success_rate = candidate.stats.success_rate
        # Normalize latency into a 0-1 "speed score" (lower latency -> higher
        # score); 2000ms is a generous ceiling for the models registered
        # today (see config/ai_models.yaml's inference_ms_p50 benchmarks).
        latency = candidate.stats.average_latency_ms
        speed_score = 1.0 - min(latency / 2000.0, 1.0) if latency > 0 else 0.5
        cost_score = 1.0 / candidate.estimated_cost_weight

        if preference == RoutingPreference.LATENCY_FIRST:
            weights = (0.2, 0.7, 0.1)  # success, speed, cost
        elif preference == RoutingPreference.QUALITY_FIRST:
            weights = (0.8, 0.1, 0.1)
        elif preference == RoutingPreference.COST_OPTIMIZED:
            # Under real GPU congestion, weight cost heavily; otherwise
            # behave like BALANCED so cost-optimized mode doesn't sacrifice
            # quality when there's no actual congestion to justify it.
            weights = (0.2, 0.2, 0.6) if load.is_congested else (0.4, 0.3, 0.3)
        else:  # BALANCED
            weights = (0.4, 0.3, 0.3)

        success_weight, speed_weight, cost_weight = weights
        return success_rate * success_weight + speed_score * speed_weight + cost_score * cost_weight

    @staticmethod
    def _build_rationale(
        chosen: RoutingCandidate,
        preference: RoutingPreference,
        load: GpuLoadSnapshot,
        scored: list[tuple[RoutingCandidate, float]],
    ) -> str:
        others = [f"{c.registry_key}={score:.3f}" for c, score in scored if c is not chosen]
        others_str = f" over {', '.join(others)}" if others else ""
        congestion_note = f", GPU congested at {load.utilization_percent:.0f}%" if load.is_congested else ""
        return (
            f"Selected '{chosen.registry_key}' under {preference.value} policy "
            f"(success_rate={chosen.stats.success_rate:.2f}, "
            f"avg_latency_ms={chosen.stats.average_latency_ms:.0f}){others_str}{congestion_note}"
        )
