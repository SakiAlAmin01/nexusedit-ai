"""
Unit tests for src.core.ai_orchestrator.training_orchestrator.
"""

import pytest

from src.core.ai_orchestrator.abstractions import ModelMetadata, ModelSource, ModelStatus, TaskType
from src.core.ai_orchestrator.exceptions import DatasetQualityGateError
from src.core.ai_orchestrator.promotion import AutoPromotionService, ChampionChallengerComparator
from src.core.ai_orchestrator.registry import ModelRegistry
from src.core.ai_orchestrator.training_orchestrator import (
    DatasetQualityGate,
    DatasetSample,
    QualityGateConfig,
    TrainingOrchestrator,
)
from tests.unit.ai_orchestrator.fakes import FakeEvaluator


def _good_sample(uri="s3://bucket/good.png"):
    return DatasetSample(uri=uri, width=1024, height=1024, contrast_score=0.5, annotation_confidence=0.9)


class FakeTrainer:
    """A fake Trainer that returns a fixed weights URI and fixed per-sample scores."""

    def __init__(self, scores: list[float]):
        self.scores = scores
        self.trained_from = None

    def train(self, dataset_signature: str, base_weights_uri: str) -> str:
        self.trained_from = base_weights_uri
        return f"/fake/weights/{dataset_signature}.pt"

    def evaluate(self, weights_uri: str, evaluator) -> list[float]:  # noqa: ANN001
        return self.scores


# --- Quality gate tests ------------------------------------------------------------


def test_quality_gate_accepts_a_good_sample():
    gate = DatasetQualityGate()
    gate.validate(_good_sample())  # should not raise


def test_quality_gate_rejects_low_resolution():
    gate = DatasetQualityGate(QualityGateConfig(min_resolution=(512, 512)))
    sample = DatasetSample(uri="x", width=100, height=100, contrast_score=0.5, annotation_confidence=0.9)

    with pytest.raises(DatasetQualityGateError):
        gate.validate(sample)


def test_quality_gate_rejects_low_contrast():
    gate = DatasetQualityGate(QualityGateConfig(min_contrast_score=0.3))
    sample = DatasetSample(uri="x", width=1024, height=1024, contrast_score=0.05, annotation_confidence=0.9)

    with pytest.raises(DatasetQualityGateError):
        gate.validate(sample)


def test_quality_gate_rejects_low_annotation_confidence():
    gate = DatasetQualityGate(QualityGateConfig(min_annotation_confidence=0.8))
    sample = DatasetSample(uri="x", width=1024, height=1024, contrast_score=0.5, annotation_confidence=0.2)

    with pytest.raises(DatasetQualityGateError):
        gate.validate(sample)


def test_filter_valid_splits_accepted_and_rejected():
    gate = DatasetQualityGate()
    good = _good_sample("good")
    bad = DatasetSample(uri="bad", width=10, height=10, contrast_score=0.5, annotation_confidence=0.9)

    accepted, rejections = gate.filter_valid([good, bad])

    assert accepted == [good]
    assert len(rejections) == 1
    assert "bad" in rejections[0]


# --- Training orchestrator tests ----------------------------------------------------


def _champion_metadata() -> ModelMetadata:
    return ModelMetadata(
        model_id="champ",
        version="1.0",
        task_type=TaskType.SEGMENTATION,
        source=ModelSource.FOUNDATION,
        architecture="test",
        weights_uri="/fake/champ.pt",
        status=ModelStatus.CHAMPION,
    )


def _build_orchestrator(registry: ModelRegistry) -> TrainingOrchestrator:
    evaluator = FakeEvaluator()
    promotion_service = AutoPromotionService(registry, ChampionChallengerComparator(evaluator))
    return TrainingOrchestrator(registry, DatasetQualityGate(), evaluator, promotion_service)


def test_training_job_promotes_a_winning_challenger():
    registry = ModelRegistry()
    registry.register_metadata(_champion_metadata())
    orchestrator = _build_orchestrator(registry)
    trainer = FakeTrainer(scores=[0.95] * 50)

    # Patch evaluate to return champion-losing scores when called with champion weights
    original_evaluate = trainer.evaluate

    def evaluate(weights_uri, evaluator):  # noqa: ANN001
        if weights_uri == "/fake/champ.pt":
            return [0.7] * 50
        return original_evaluate(weights_uri, evaluator)

    trainer.evaluate = evaluate

    result = orchestrator.run(
        task_type=TaskType.SEGMENTATION,
        candidate_samples=[_good_sample(f"s{i}") for i in range(5)],
        trainer=trainer,
        dataset_signature="dvc-abc123",
        challenger_version="0.1.0",
        model_id="custom-seg",
        architecture="test-arch",
    )

    assert result.promoted is True
    assert registry.get_champion(TaskType.SEGMENTATION).model_id == "custom-seg"
    assert trainer.trained_from == "/fake/champ.pt"


def test_training_job_does_not_promote_a_losing_challenger():
    registry = ModelRegistry()
    registry.register_metadata(_champion_metadata())
    orchestrator = _build_orchestrator(registry)
    trainer = FakeTrainer(scores=[0.5] * 50)  # worse than champion

    def evaluate(weights_uri, evaluator):  # noqa: ANN001
        return [0.9] * 50 if weights_uri == "/fake/champ.pt" else [0.5] * 50

    trainer.evaluate = evaluate

    result = orchestrator.run(
        task_type=TaskType.SEGMENTATION,
        candidate_samples=[_good_sample(f"s{i}") for i in range(5)],
        trainer=trainer,
        dataset_signature="dvc-abc123",
        challenger_version="0.1.0",
        model_id="custom-seg",
        architecture="test-arch",
    )

    assert result.promoted is False
    assert registry.get_champion(TaskType.SEGMENTATION).model_id == "champ"


def test_training_job_raises_when_all_samples_are_rejected():
    registry = ModelRegistry()
    registry.register_metadata(_champion_metadata())
    orchestrator = _build_orchestrator(registry)
    bad_samples = [DatasetSample(uri="bad", width=1, height=1, contrast_score=0.0, annotation_confidence=0.0)]

    with pytest.raises(DatasetQualityGateError):
        orchestrator.run(
            task_type=TaskType.SEGMENTATION,
            candidate_samples=bad_samples,
            trainer=FakeTrainer(scores=[0.9]),
            dataset_signature="dvc-abc123",
            challenger_version="0.1.0",
            model_id="custom-seg",
            architecture="test-arch",
        )
