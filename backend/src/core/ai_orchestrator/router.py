"""
The Intelligent Inference Router.

Per Prompt 06 (1.3.A): analyzes the requested task and routes it to the
most efficient model — the current champion by default, with cascading
support for tasks that benefit from a lightweight-then-heavy pipeline.
"""

from dataclasses import dataclass

from src.core.ai_orchestrator.abstractions import (
    AIModel,
    InferenceRequest,
    Pipeline,
    PredictionResult,
    TaskType,
)
from src.core.ai_orchestrator.circuit_breaker import CircuitBreaker
from src.core.ai_orchestrator.decision_engine import DecisionEngine, GpuLoadSnapshot, RoutingPreference
from src.core.ai_orchestrator.exceptions import ModelInferenceError, ModelNotFoundError
from src.core.ai_orchestrator.registry import ModelRegistry
from src.core.ai_orchestrator.warm_pool import ModelResidencyManager
from src.logging.logger import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class CascadeStage:
    """One stage of a cascading pipeline.

    Attributes:
        registry_key: Which registered model serves this stage.
        min_confidence_to_stop: If this stage's output confidence meets or
            exceeds this threshold, the cascade stops here and returns this
            stage's result rather than running subsequent (more expensive)
            stages — the whole point of cascading is to avoid paying for
            the heavy model when the light one was already confident enough.
    """

    registry_key: str
    min_confidence_to_stop: float = 1.1  # > 1.0 means "never stop early" by default


class CascadePipeline(Pipeline):
    """Runs a sequence of models, stopping early if an earlier stage is confident enough.

    Example (Prompt 06, 1.3.A): a lightweight detector identifies candidate
    regions; if confident, stop there; otherwise hand off to a heavier
    specialized segmentation model for refinement.
    """

    def __init__(self, registry: ModelRegistry, stages: list[CascadeStage]) -> None:
        """Initializes the pipeline.

        Args:
            registry: The model registry to resolve each stage's adapter from.
            stages: Ordered list of stages to run.
        """
        if not stages:
            raise ValueError("CascadePipeline requires at least one stage.")
        self._registry = registry
        self._stages = stages

    async def run(self, request: InferenceRequest) -> PredictionResult:
        """Runs each stage in order, short-circuiting on sufficient confidence.

        Args:
            request: The initial task input, passed unchanged to each stage
                (stages that need the previous stage's output should be
                composed via a task-specific Pipeline subclass instead —
                this generic implementation covers the common "try cheap,
                escalate to expensive" case without assuming inter-stage
                data dependencies).

        Returns:
            The first stage's result that met its confidence threshold, or
            the final stage's result if none did.
        """
        result: PredictionResult | None = None
        for stage in self._stages:
            model = self._registry.get_adapter(stage.registry_key)
            result = await model.predict(request)
            logger.info(
                "cascade_stage_complete",
                extra={
                    "extra_fields": {
                        "request_id": str(request.request_id),
                        "stage_model": stage.registry_key,
                        "confidence": result.confidence,
                    }
                },
            )
            if result.confidence >= stage.min_confidence_to_stop:
                return result
        assert result is not None  # guaranteed by the non-empty stages check in __init__
        return result


class InferenceRouter:
    """Routes an inference request to the best available model or pipeline.

    Selection logic (Prompt 06, 1.3.A, "Dynamic Selection"):
    1. If a cascade is registered for this task, use it.
    2. Otherwise, use the task's champion model, wrapped in a circuit
       breaker against a designated fallback if one is configured.
    3. Otherwise, use the champion directly with no fallback protection
       (acceptable only for non-critical/experimental tasks — see the
       module README's Security & Reliability Considerations).
    """

    def __init__(
        self,
        registry: ModelRegistry,
        decision_engine: DecisionEngine | None = None,
        residency_manager: ModelResidencyManager | None = None,
    ) -> None:
        """Initializes the router.

        Args:
            registry: The model registry to resolve models from.
            decision_engine: Optional Decision Engine for policy-driven
                candidate selection (see `route_with_policy`). Diagnostic/
                direct-champion routing via `route()` doesn't need this.
            residency_manager: Optional warm-up usage tracker; if supplied,
                every real invocation (via `route` or `route_with_policy`)
                is recorded against it.
        """
        self._registry = registry
        self._cascades: dict[TaskType, CascadePipeline] = {}
        self._circuit_breakers: dict[TaskType, CircuitBreaker] = {}
        self._decision_engine = decision_engine
        self._residency_manager = residency_manager
        self._policy_candidates: dict[TaskType, list[str]] = {}

    def register_cascade(self, task_type: TaskType, cascade: CascadePipeline) -> None:
        """Registers a cascading pipeline as the routing strategy for a task."""
        self._cascades[task_type] = cascade

    def register_circuit_breaker(self, task_type: TaskType, breaker: CircuitBreaker) -> None:
        """Registers a circuit-breaker-wrapped model as the routing strategy for a task."""
        self._circuit_breakers[task_type] = breaker

    def register_policy_candidates(self, task_type: TaskType, candidate_keys: list[str]) -> None:
        """Registers which models are eligible for Decision-Engine-driven selection for a task.

        Args:
            task_type: The task these candidates serve.
            candidate_keys: Registry keys eligible for `route_with_policy` to choose between.
        """
        self._policy_candidates[task_type] = candidate_keys

    async def route(self, request: InferenceRequest) -> PredictionResult:
        """Selects and invokes the appropriate model/pipeline for this request.

        Args:
            request: The inference request to route.

        Returns:
            The resulting PredictionResult.
        """
        if request.task_type in self._cascades:
            return await self._cascades[request.task_type].run(request)

        if request.task_type in self._circuit_breakers:
            return await self._circuit_breakers[request.task_type].predict(request)

        champion_meta = self._registry.get_champion(request.task_type)
        champion: AIModel = self._registry.get_adapter(champion_meta.registry_key)
        result = await champion.predict(request)
        self._record_residency(champion_meta.registry_key)
        return result

    async def route_with_policy(
        self,
        request: InferenceRequest,
        *,
        preference: RoutingPreference | None = None,
        gpu_load: GpuLoadSnapshot | None = None,
    ) -> PredictionResult:
        """Routes using the Decision Engine's policy-driven candidate selection.

        Per Prompt 06 Part 2 (2.3): chooses among the task's registered
        policy candidates based on historical success rate, latency, cost,
        and the active routing preference (fast/HQ/cost-optimized/balanced)
        — rather than always using a single fixed champion. Feeds the
        outcome back into the Decision Engine's stats either way.

        Args:
            request: The inference request to route.
            preference: Explicit routing preference for this call (e.g.
                from a user's UI toggle). Falls back to the policy
                registry's per-task default if not supplied.
            gpu_load: Current GPU congestion snapshot, if available.

        Returns:
            The resulting PredictionResult.

        Raises:
            ModelNotFoundError: If no Decision Engine is configured, or no
                policy candidates are registered for this task.
        """
        if self._decision_engine is None:
            raise ModelNotFoundError("no DecisionEngine configured on this router")
        candidates = self._policy_candidates.get(request.task_type)
        if not candidates:
            raise ModelNotFoundError(f"no policy candidates registered for '{request.task_type.value}'")

        decision = self._decision_engine.decide(
            request.task_type, candidates, preference=preference, gpu_load=gpu_load
        )
        model = self._registry.get_adapter(decision.registry_key)

        try:
            result = await model.predict(request)
        except ModelInferenceError:
            self._decision_engine.record_outcome(decision.registry_key, succeeded=False)
            raise

        self._decision_engine.record_outcome(
            decision.registry_key, succeeded=True, latency_ms=result.latency_ms
        )
        self._record_residency(decision.registry_key)
        return result

    def _record_residency(self, registry_key: str) -> None:
        if self._residency_manager is not None:
            self._residency_manager.record_invocation(registry_key)

    def explain_routing(self, task_type: TaskType) -> dict[str, str]:
        """Returns a human-readable description of how a task would be routed.

        Used by the `/api/v1/ai/route` diagnostic endpoint and useful in
        tests/debugging without actually running inference.

        Args:
            task_type: The task to explain routing for.

        Returns:
            A dict describing the routing strategy that would be used.
        """
        if task_type in self._cascades:
            cascade = self._cascades[task_type]
            return {
                "strategy": "cascade",
                "stages": ", ".join(s.registry_key for s in cascade._stages),  # noqa: SLF001
            }
        if task_type in self._circuit_breakers:
            breaker = self._circuit_breakers[task_type]
            return {
                "strategy": "circuit_breaker",
                "primary": breaker._primary.metadata.registry_key,  # noqa: SLF001
                "fallback": breaker._fallback.metadata.registry_key,  # noqa: SLF001
                "state": breaker.state.value,
            }
        if task_type in self._policy_candidates and self._decision_engine is not None:
            return {
                "strategy": "policy_driven",
                "candidates": ", ".join(self._policy_candidates[task_type]),
            }
        champion_meta = self._registry.get_champion(task_type)
        return {"strategy": "direct_champion", "model": champion_meta.registry_key}
