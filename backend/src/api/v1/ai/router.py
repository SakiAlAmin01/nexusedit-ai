"""
AI orchestrator diagnostics API.

Read-only visibility into the model registry and router for operators and
the admin console (Phase 8), plus an admin-gated manual promotion trigger.
Real image-processing endpoints that consume `InferenceRouter.route()` as
part of a user-facing feature are Phase 3's responsibility, not this module's.
"""

from fastapi import APIRouter, Depends, Query

from src.api.v1.auth.dependencies import require_role
from src.core.ai_orchestrator.abstractions import Evaluator, TaskType
from src.core.ai_orchestrator.bootstrap import get_ai_registry, get_inference_router
from src.core.ai_orchestrator.exceptions import PromotionCriteriaNotMetError
from src.core.ai_orchestrator.promotion import AutoPromotionService, ChampionChallengerComparator
from src.domain.identity.value_objects import Role
from src.utilities.response_envelope import success_envelope
from src.validators.ai_schemas import (
    ModelMetadataResponse,
    PromotionRequest,
    PromotionResponse,
    RoutingExplanationResponse,
)

router = APIRouter(prefix="/ai", tags=["AI Orchestrator"])


class _PrecomputedScoreEvaluator(Evaluator):
    """Stand-in Evaluator for the manual `/promote` endpoint.

    `ChampionChallengerComparator.compare()` only needs an Evaluator for its
    `metric_name` label -- it operates on pre-computed scores supplied
    directly in the request body, not raw predictions, so `score()` is
    never invoked on this path.
    """

    @property
    def metric_name(self) -> str:
        return "manual"

    def score(self, prediction, ground_truth) -> float:  # noqa: ANN001
        raise NotImplementedError("This endpoint receives pre-computed scores; score() is unused.")


@router.get(
    "/models",
    response_model=list[ModelMetadataResponse],
    summary="List every registered AI model and its lifecycle status",
)
async def list_models(task_type: TaskType | None = Query(default=None)) -> dict:
    """Returns registry metadata for every model, optionally filtered by task."""
    registry = get_ai_registry()
    models = registry.list_all(task_type)
    return success_envelope(
        [
            ModelMetadataResponse(
                model_id=m.model_id,
                version=m.version,
                task_type=m.task_type.value,
                source=m.source.value,
                architecture=m.architecture,
                benchmarks=m.benchmarks,
                license=m.license,
                status=m.status.value,
                registered_at=m.registered_at,
            ).model_dump()
            for m in models
        ]
    )


@router.get(
    "/route",
    response_model=RoutingExplanationResponse,
    summary="Explain how a task would currently be routed, without running inference",
)
async def explain_routing(task_type: TaskType) -> dict:
    """Returns the routing strategy (direct/cascade/circuit-breaker) for a task."""
    inference_router = get_inference_router()
    explanation = inference_router.explain_routing(task_type)
    return success_envelope(
        RoutingExplanationResponse(task_type=task_type.value, routing=explanation).model_dump()
    )


@router.post(
    "/promote",
    response_model=PromotionResponse,
    summary="Manually evaluate a challenger against the current champion",
    dependencies=[Depends(require_role(Role.ADMIN))],
    responses={422: {"description": "Challenger did not meet the promotion bar."}},
)
async def promote_challenger(body: PromotionRequest) -> dict:
    """Runs the same statistical comparison the automated training loop uses.

    Admin-only: the intended path for routine promotions is
    `TrainingOrchestrator` running on a schedule (see `scheduler.py`); this
    endpoint exists for manually re-running a comparison (e.g. after
    gathering more benchmark samples) without invoking a full training job.
    """
    registry = get_ai_registry()
    comparator = ChampionChallengerComparator(_PrecomputedScoreEvaluator())
    service = AutoPromotionService(registry, comparator)

    try:
        result = service.evaluate_and_promote(
            body.challenger_key, body.champion_scores, body.challenger_scores
        )
    except PromotionCriteriaNotMetError:
        comparison = comparator.compare(body.champion_scores, body.challenger_scores)
        return success_envelope(
            PromotionResponse(
                promoted=False,
                champion_mean=comparison.champion_mean,
                challenger_mean=comparison.challenger_mean,
                delta=comparison.delta,
                p_value=comparison.p_value,
            ).model_dump()
        )

    return success_envelope(
        PromotionResponse(
            promoted=True,
            champion_mean=result.champion_mean,
            challenger_mean=result.challenger_mean,
            delta=result.delta,
            p_value=result.p_value,
        ).model_dump()
    )
