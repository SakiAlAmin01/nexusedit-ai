"""
DAG Workflow Manager.

Per Prompt 06 Part 2 (2.2.B): most advanced AI tasks are a sequence of
models, each feeding the next (detect -> segment -> restore/upscale), with
execution context passed between steps. This is distinct from
`router.py`'s `CascadePipeline`, which runs independent attempts at *the
same* task and stops at the first confident one -- a DAG step actively
transforms its input for the *next* step, and every step always runs (no
early-stop), since each step does a different job, not the same job more
thoroughly.
"""

from dataclasses import dataclass
from typing import Any, Callable

from src.core.ai_orchestrator.abstractions import InferenceRequest, Pipeline, PredictionResult, TaskType
from src.core.ai_orchestrator.registry import ModelRegistry
from src.logging.logger import get_logger

logger = get_logger(__name__)

# A step's context_fn receives the previous step's PredictionResult (None
# for the first step) and the shared context dict accumulated so far, and
# returns the payload for this step's InferenceRequest -- this is the real
# "pass execution context between steps" mechanism Prompt 06 2.2.B asks
# for, not just a linear list of independent calls.
ContextBuilder = Callable[[PredictionResult | None, dict[str, Any]], dict[str, Any]]


@dataclass(frozen=True, slots=True)
class DAGStep:
    """One node in the workflow DAG.

    Attributes:
        name: Human-readable step name, used in logs and the final trace
            (e.g. "detect", "segment", "restore").
        task_type: Which task this step performs.
        registry_key: Which specific registered model serves this step
            (DAG steps are pinned to a specific model, not the task's
            current champion, since a pipeline is often validated against
            a specific model combination -- swap explicitly if the champion changes).
        build_payload: Builds this step's request payload from the prior
            step's result and the running context.
    """

    name: str
    task_type: TaskType
    registry_key: str
    build_payload: ContextBuilder


@dataclass(frozen=True, slots=True)
class DAGStepTrace:
    """Record of one executed step, for the final workflow trace/audit log."""

    name: str
    registry_key: str
    confidence: float
    latency_ms: float


@dataclass(frozen=True, slots=True)
class DAGResult:
    """Outcome of running a full DAG pipeline.

    Attributes:
        final_result: The last step's PredictionResult.
        trace: Every step's outcome, in execution order -- the audit trail
            Prompt 06 2.3 calls for ("why did the system pick X"), extended
            here to "what did each stage of a multi-model workflow produce."
        context: The final accumulated context dict, in case a caller needs
            an intermediate value that isn't part of the final result.
    """

    final_result: PredictionResult
    trace: list[DAGStepTrace]
    context: dict[str, Any]


class DAGPipeline(Pipeline):
    """Executes a linear chain of DAG steps, threading context between them.

    A linear chain (not a branching graph) covers every example in Prompt
    06 Part 2 (detect -> segment -> restore) and the AI/ML Architecture
    Blueprint's pipeline. Branching/merging DAG execution is real added
    complexity with no current concrete use case -- extending `steps` to a
    dependency graph instead of a list is the natural upgrade path if a
    future workflow genuinely needs to fan out/in, without changing how any
    existing linear pipeline is defined.
    """

    def __init__(self, registry: ModelRegistry, steps: list[DAGStep]) -> None:
        if not steps:
            raise ValueError("DAGPipeline requires at least one step.")
        self._registry = registry
        self._steps = steps

    async def run(self, request: InferenceRequest) -> PredictionResult:
        """Runs every step in order, feeding each step's output into the next's input.

        Args:
            request: The initial request. Its `payload` seeds the shared
                context dict under the key "initial_payload"; most
                pipelines' first step will read from there.

        Returns:
            The final step's PredictionResult (trace/context are available
            via `run_with_trace` if the caller wants the full audit trail).
        """
        result = await self.run_with_trace(request)
        return result.final_result

    async def run_with_trace(self, request: InferenceRequest) -> DAGResult:
        """Like `run`, but returns the full step-by-step trace and final context.

        Args:
            request: The initial request.

        Returns:
            The DAGResult with every step's outcome recorded.
        """
        context: dict[str, Any] = {"initial_payload": dict(request.payload)}
        previous_result: PredictionResult | None = None
        trace: list[DAGStepTrace] = []

        for step in self._steps:
            payload = step.build_payload(previous_result, context)
            step_request = InferenceRequest(
                task_type=step.task_type, payload=payload, constraints=request.constraints
            )

            model = self._registry.get_adapter(step.registry_key)
            result = await model.predict(step_request)

            trace.append(
                DAGStepTrace(
                    name=step.name,
                    registry_key=step.registry_key,
                    confidence=result.confidence,
                    latency_ms=result.latency_ms,
                )
            )
            logger.info(
                "dag_step_complete",
                extra={
                    "extra_fields": {
                        "request_id": str(request.request_id),
                        "step": step.name,
                        "model": step.registry_key,
                        "confidence": result.confidence,
                    }
                },
            )

            context[step.name] = result.output
            previous_result = result

        assert previous_result is not None  # guaranteed non-empty steps in __init__
        return DAGResult(final_result=previous_result, trace=trace, context=context)


def passthrough_context_builder(initial_payload_key: str = "initial_payload") -> ContextBuilder:
    """A ready-made ContextBuilder for a pipeline's first step.

    Simply passes the request's original payload through unchanged -- the
    common case for a first step that just needs the original input.

    Args:
        initial_payload_key: The context key holding the original payload
            (matches `DAGPipeline.run_with_trace`'s default).

    Returns:
        A ContextBuilder suitable for a DAGStep's `build_payload`.
    """

    def _build(_previous: PredictionResult | None, context: dict[str, Any]) -> dict[str, Any]:
        return dict(context[initial_payload_key])

    return _build
