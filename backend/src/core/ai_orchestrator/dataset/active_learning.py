"""
Active Learning Selector.

Per Prompt 06 Part 3 (3.3): the system proactively decides which data is
"worth" learning from, rather than treating all incoming data equally.
Pure, stateless scoring logic -- fully testable without models, storage, or
GPU, same category as `promotion.py`'s statistical comparison.
"""

from dataclasses import dataclass
from enum import Enum


class AnnotationDisposition(str, Enum):
    """Where a sample goes based on its teacher-model confidence, per Prompt 06 3.2.B."""

    GOLD = "gold"  # confidence > upper threshold: auto-accepted as ground truth
    HUMAN_REVIEW = "human_review"  # confidence < lower threshold: needs HITL review
    SILVER = "silver"  # in between: usable but not fully trusted


@dataclass(frozen=True, slots=True)
class ActiveLearningConfig:
    """Attributes:
    gold_confidence_threshold: At or above this, auto-annotation is
        trusted enough to enter the Gold dataset untouched (Prompt 06's
        example: > 0.90).
    human_review_confidence_threshold: Below this, a sample is flagged for
        human review rather than auto-annotated (Prompt 06's example: < 0.60).
    """

    gold_confidence_threshold: float = 0.90
    human_review_confidence_threshold: float = 0.60


@dataclass(frozen=True, slots=True)
class SampleEvaluation:
    """One candidate sample's active-learning evaluation.

    Attributes:
        sample_id: Identifier for the evaluated sample (e.g. a storage key).
        confidence: The teacher model's confidence on this sample.
        disposition: Which tier this confidence routes the sample to.
        information_density: How much this sample "challenges" current
            model knowledge -- here approximated as `1.0 - confidence`,
            clipped to only the human-review range (0 outside it), since
            only low-confidence samples are informative to learn from. A
            real deployment might instead use prediction entropy across an
            ensemble, or disagreement between two teacher models --
            swappable without changing the disposition logic.
    """

    sample_id: str
    confidence: float
    disposition: AnnotationDisposition
    information_density: float


class ActiveLearningSelector:
    """Classifies auto-annotated samples by confidence and ranks the ones worth human review."""

    def __init__(self, config: ActiveLearningConfig | None = None) -> None:
        self._config = config or ActiveLearningConfig()

    def evaluate(self, sample_id: str, confidence: float) -> SampleEvaluation:
        """Classifies one sample's disposition and information density.

        Args:
            sample_id: Identifier for the sample being evaluated.
            confidence: The teacher (annotation) model's confidence score, in [0, 1].

        Returns:
            The full SampleEvaluation.

        Raises:
            ValueError: If confidence isn't in [0, 1].
        """
        if not 0.0 <= confidence <= 1.0:
            raise ValueError(f"confidence must be in [0, 1], got {confidence}")

        if confidence >= self._config.gold_confidence_threshold:
            disposition = AnnotationDisposition.GOLD
        elif confidence < self._config.human_review_confidence_threshold:
            disposition = AnnotationDisposition.HUMAN_REVIEW
        else:
            disposition = AnnotationDisposition.SILVER

        information_density = (
            1.0 - confidence if disposition == AnnotationDisposition.HUMAN_REVIEW else 0.0
        )

        return SampleEvaluation(
            sample_id=sample_id,
            confidence=confidence,
            disposition=disposition,
            information_density=information_density,
        )

    def rank_for_human_review(
        self, evaluations: list[SampleEvaluation], *, limit: int
    ) -> list[SampleEvaluation]:
        """Ranks human-review-flagged samples by information density, most valuable first.

        Args:
            evaluations: A batch of prior `evaluate()` results.
            limit: Maximum number of samples to return -- a HITL review
                queue has finite human capacity, so this selects the
                highest-value subset rather than dumping everything on reviewers.

        Returns:
            Up to `limit` HUMAN_REVIEW-disposition evaluations, sorted by
            information_density descending (most uncertain / most valuable to label first).
        """
        review_candidates = [e for e in evaluations if e.disposition == AnnotationDisposition.HUMAN_REVIEW]
        review_candidates.sort(key=lambda e: e.information_density, reverse=True)
        return review_candidates[:limit]
