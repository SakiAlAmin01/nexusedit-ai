"""
Champion/Challenger auto-promotion.

This is the mechanism behind the "if a model performs better, automatically
start using it" requirement, and Prompt 06's success metric (1.5): "a delta
in accuracy over the baseline must be measurable and statistically
significant before any custom model is promoted to production." A
challenger — whether a freshly fine-tuned custom model or a newly
integrated foundation model — never serves production traffic until it
wins this comparison. This applies uniformly regardless of source
(Prompt 06, 1.2): a new foundation model release is just as much a
"challenger" as a custom fine-tune.
"""

import math
from dataclasses import dataclass

from src.core.ai_orchestrator.abstractions import Evaluator, ModelMetadata, TaskType
from src.core.ai_orchestrator.exceptions import PromotionCriteriaNotMetError
from src.core.ai_orchestrator.registry import ModelRegistry
from src.logging.logger import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class ComparisonResult:
    """The outcome of comparing a challenger against the current champion.

    Attributes:
        champion_mean: Mean score of the champion's benchmark samples.
        challenger_mean: Mean score of the challenger's benchmark samples.
        delta: challenger_mean - champion_mean (positive = challenger better).
        p_value: Two-sample z-test p-value for the difference in means.
        is_significant: Whether `p_value` is below the configured significance level.
        should_promote: True only if the challenger is both better AND significant.
    """

    champion_mean: float
    challenger_mean: float
    delta: float
    p_value: float
    is_significant: bool
    should_promote: bool


class ChampionChallengerComparator:
    """Runs both models against the same benchmark set and compares statistically.

    Uses a two-sample z-test on the mean metric score. This is a
    deliberately simple, well-understood test appropriate for the
    benchmark-set sizes typical of an evaluation harness (tens to
    thousands of samples); if the evaluation harness ever needs paired
    (same-input) comparison or non-normal metric distributions, swap the
    significance calculation in `_z_test` — the public interface here
    would not need to change.
    """

    def __init__(self, evaluator: Evaluator, significance_level: float = 0.05) -> None:
        """Initializes the comparator.

        Args:
            evaluator: The metric to compare champion vs. challenger on.
                Must be the same evaluator used to produce both models'
                `benchmarks` metadata, or the comparison is meaningless.
            significance_level: Maximum p-value to consider the difference
                statistically significant (default: 0.05, i.e. 95% confidence).
        """
        self._evaluator = evaluator
        self._significance_level = significance_level

    def compare(
        self, champion_scores: list[float], challenger_scores: list[float]
    ) -> ComparisonResult:
        """Compares two sets of per-sample benchmark scores.

        Args:
            champion_scores: One score per benchmark sample for the champion.
            challenger_scores: One score per benchmark sample for the challenger,
                evaluated on the *same* benchmark set as the champion.

        Returns:
            The full comparison result, including whether promotion criteria are met.

        Raises:
            ValueError: If either score list is empty.
        """
        if not champion_scores or not challenger_scores:
            raise ValueError("Both champion_scores and challenger_scores must be non-empty.")

        champion_mean = sum(champion_scores) / len(champion_scores)
        challenger_mean = sum(challenger_scores) / len(challenger_scores)
        delta = challenger_mean - champion_mean

        p_value = self._z_test(champion_scores, challenger_scores)
        is_significant = p_value < self._significance_level
        should_promote = delta > 0 and is_significant

        return ComparisonResult(
            champion_mean=champion_mean,
            challenger_mean=challenger_mean,
            delta=delta,
            p_value=p_value,
            is_significant=is_significant,
            should_promote=should_promote,
        )

    @staticmethod
    def _z_test(sample_a: list[float], sample_b: list[float]) -> float:
        """Two-sample z-test p-value (two-tailed) for a difference in means.

        A pure-stdlib implementation (no scipy dependency) since this is
        the only place in the codebase that needs it — appropriate per the
        KISS principle rather than pulling in a heavy dependency for one function.

        Args:
            sample_a: First sample's scores.
            sample_b: Second sample's scores.

        Returns:
            The two-tailed p-value for the null hypothesis that both
            samples are drawn from distributions with equal means.
        """
        n_a, n_b = len(sample_a), len(sample_b)
        mean_a = sum(sample_a) / n_a
        mean_b = sum(sample_b) / n_b

        if n_a < 2 or n_b < 2:
            # Not enough samples for a variance estimate; treat as inconclusive.
            return 1.0

        var_a = sum((x - mean_a) ** 2 for x in sample_a) / (n_a - 1)
        var_b = sum((x - mean_b) ** 2 for x in sample_b) / (n_b - 1)

        standard_error = math.sqrt(var_a / n_a + var_b / n_b)
        if standard_error == 0:
            # Identical distributions with zero variance: significant only if means differ.
            return 0.0 if mean_a != mean_b else 1.0

        z = (mean_b - mean_a) / standard_error
        return 2 * (1 - _standard_normal_cdf(abs(z)))


class AutoPromotionService:
    """Orchestrates evaluating a challenger and promoting it if it wins.

    This is the concrete implementation of "if my model works better,
    replace [the current one] with it automatically": nothing about this
    service cares whether the challenger is a custom fine-tune or a newer
    foundation-model release — both are challengers evaluated the same way.
    """

    def __init__(self, registry: ModelRegistry, comparator: ChampionChallengerComparator) -> None:
        """Initializes the service.

        Args:
            registry: The model registry to read champion/challenger metadata
                from and to call `promote()` on.
            comparator: The statistical comparator to use for the decision.
        """
        self._registry = registry
        self._comparator = comparator

    def evaluate_and_promote(
        self,
        challenger_key: str,
        champion_scores: list[float],
        challenger_scores: list[float],
    ) -> ComparisonResult:
        """Evaluates a challenger against the current champion and promotes it if it wins.

        Args:
            challenger_key: Registry key of the challenger to evaluate.
            champion_scores: Per-sample benchmark scores for the current champion.
            challenger_scores: Per-sample benchmark scores for the challenger,
                on the same benchmark set.

        Returns:
            The comparison result, regardless of outcome.

        Raises:
            PromotionCriteriaNotMetError: If the challenger did not win —
                raised (rather than just returned as a False result) so
                calling code (e.g. a scheduled retraining job) can't
                accidentally ignore a failed promotion attempt.
        """
        challenger = self._registry.get_metadata(challenger_key)
        result = self._comparator.compare(champion_scores, challenger_scores)

        log_fields = {
            "challenger": challenger_key,
            "task_type": challenger.task_type.value,
            "champion_mean": result.champion_mean,
            "challenger_mean": result.challenger_mean,
            "delta": result.delta,
            "p_value": result.p_value,
        }

        if not result.should_promote:
            logger.info("promotion_rejected", extra={"extra_fields": log_fields})
            raise PromotionCriteriaNotMetError(
                f"delta={result.delta:.4f}, p_value={result.p_value:.4f} "
                f"(needs delta > 0 and p_value < significance level)"
            )

        self._registry.promote(challenger_key)
        logger.info("promotion_succeeded", extra={"extra_fields": log_fields})
        return result

    def registered_challengers_for_task(self, task_type: TaskType) -> list[ModelMetadata]:
        """Convenience passthrough listing challengers awaiting evaluation for a task."""
        return self._registry.list_challengers(task_type)


def _standard_normal_cdf(z: float) -> float:
    """Standard normal cumulative distribution function via the error function.

    Args:
        z: The z-score to evaluate the CDF at.

    Returns:
        P(Z <= z) for a standard normal random variable Z.
    """
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))
