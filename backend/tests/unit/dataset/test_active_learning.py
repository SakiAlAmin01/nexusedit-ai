"""
Unit tests for src.core.ai_orchestrator.dataset.active_learning.
"""

import pytest

from src.core.ai_orchestrator.dataset.active_learning import (
    ActiveLearningConfig,
    ActiveLearningSelector,
    AnnotationDisposition,
)


def test_high_confidence_routes_to_gold():
    selector = ActiveLearningSelector()

    evaluation = selector.evaluate("sample-1", confidence=0.95)

    assert evaluation.disposition == AnnotationDisposition.GOLD
    assert evaluation.information_density == 0.0


def test_low_confidence_routes_to_human_review():
    selector = ActiveLearningSelector()

    evaluation = selector.evaluate("sample-2", confidence=0.4)

    assert evaluation.disposition == AnnotationDisposition.HUMAN_REVIEW
    assert evaluation.information_density == pytest.approx(0.6)


def test_middling_confidence_routes_to_silver():
    selector = ActiveLearningSelector()

    evaluation = selector.evaluate("sample-3", confidence=0.75)

    assert evaluation.disposition == AnnotationDisposition.SILVER


def test_custom_thresholds_are_respected():
    config = ActiveLearningConfig(gold_confidence_threshold=0.99, human_review_confidence_threshold=0.1)
    selector = ActiveLearningSelector(config)

    assert selector.evaluate("s1", confidence=0.95).disposition == AnnotationDisposition.SILVER
    assert selector.evaluate("s2", confidence=0.05).disposition == AnnotationDisposition.HUMAN_REVIEW


@pytest.mark.parametrize("confidence", [-0.1, 1.1])
def test_rejects_out_of_range_confidence(confidence):
    selector = ActiveLearningSelector()

    with pytest.raises(ValueError):
        selector.evaluate("bad", confidence=confidence)


def test_rank_for_human_review_orders_by_information_density_descending():
    selector = ActiveLearningSelector()
    evaluations = [
        selector.evaluate("very-uncertain", confidence=0.1),  # density 0.9
        selector.evaluate("somewhat-uncertain", confidence=0.5),  # density 0.5
        selector.evaluate("confident", confidence=0.95),  # GOLD, excluded
    ]

    ranked = selector.rank_for_human_review(evaluations, limit=10)

    assert [e.sample_id for e in ranked] == ["very-uncertain", "somewhat-uncertain"]


def test_rank_for_human_review_respects_limit():
    selector = ActiveLearningSelector()
    evaluations = [selector.evaluate(f"s{i}", confidence=0.3) for i in range(5)]

    ranked = selector.rank_for_human_review(evaluations, limit=2)

    assert len(ranked) == 2
