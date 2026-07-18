"""
Unit tests for src.core.ai_orchestrator.promotion.
"""

import pytest

from src.core.ai_orchestrator.abstractions import ModelMetadata, ModelSource, ModelStatus, TaskType
from src.core.ai_orchestrator.exceptions import PromotionCriteriaNotMetError
from src.core.ai_orchestrator.promotion import AutoPromotionService, ChampionChallengerComparator
from src.core.ai_orchestrator.registry import ModelRegistry
from tests.unit.ai_orchestrator.fakes import FakeEvaluator


def _metadata(model_id: str, status: ModelStatus) -> ModelMetadata:
    return ModelMetadata(
        model_id=model_id,
        version="1.0",
        task_type=TaskType.SEGMENTATION,
        source=ModelSource.CUSTOM,
        architecture="test",
        weights_uri="/fake",
        status=status,
    )


def test_comparator_detects_significant_improvement():
    comparator = ChampionChallengerComparator(FakeEvaluator(), significance_level=0.05)
    champion_scores = [0.70] * 50
    challenger_scores = [0.85] * 50

    result = comparator.compare(champion_scores, challenger_scores)

    assert result.delta == pytest.approx(0.15)
    assert result.should_promote is True


def test_comparator_rejects_when_challenger_is_worse():
    comparator = ChampionChallengerComparator(FakeEvaluator())
    champion_scores = [0.85] * 50
    challenger_scores = [0.70] * 50

    result = comparator.compare(champion_scores, challenger_scores)

    assert result.delta < 0
    assert result.should_promote is False


def test_comparator_rejects_when_difference_is_not_significant():
    """A tiny sample with high variance shouldn't be treated as a real improvement."""
    comparator = ChampionChallengerComparator(FakeEvaluator())
    champion_scores = [0.5, 0.9, 0.3, 0.95, 0.4]
    challenger_scores = [0.55, 0.85, 0.35, 0.9, 0.45]

    result = comparator.compare(champion_scores, challenger_scores)

    assert result.should_promote is False


def test_comparator_raises_on_empty_scores():
    comparator = ChampionChallengerComparator(FakeEvaluator())

    with pytest.raises(ValueError):
        comparator.compare([], [0.5])


def test_auto_promotion_service_promotes_a_winning_challenger():
    registry = ModelRegistry()
    registry.register_metadata(_metadata("champ", ModelStatus.CHAMPION))
    registry.register_metadata(_metadata("chal", ModelStatus.CHALLENGER))
    service = AutoPromotionService(registry, ChampionChallengerComparator(FakeEvaluator()))

    result = service.evaluate_and_promote("chal@1.0", [0.7] * 50, [0.9] * 50)

    assert result.should_promote is True
    assert registry.get_champion(TaskType.SEGMENTATION).model_id == "chal"


def test_auto_promotion_service_raises_and_does_not_promote_a_losing_challenger():
    registry = ModelRegistry()
    registry.register_metadata(_metadata("champ", ModelStatus.CHAMPION))
    registry.register_metadata(_metadata("chal", ModelStatus.CHALLENGER))
    service = AutoPromotionService(registry, ChampionChallengerComparator(FakeEvaluator()))

    with pytest.raises(PromotionCriteriaNotMetError):
        service.evaluate_and_promote("chal@1.0", [0.9] * 50, [0.7] * 50)

    assert registry.get_champion(TaskType.SEGMENTATION).model_id == "champ"
