"""
Unit tests for src.core.ai_orchestrator.registry.
"""

import pytest

from src.core.ai_orchestrator.abstractions import ModelMetadata, ModelSource, ModelStatus, TaskType
from src.core.ai_orchestrator.exceptions import ModelNotFoundError
from src.core.ai_orchestrator.registry import ModelRegistry
from tests.unit.ai_orchestrator.fakes import FakeAIModel


def _metadata(model_id="model-a", version="1.0", status=ModelStatus.CHAMPION, task=TaskType.SEGMENTATION):
    return ModelMetadata(
        model_id=model_id,
        version=version,
        task_type=task,
        source=ModelSource.FOUNDATION,
        architecture="test-arch",
        weights_uri="/fake/path",
        status=status,
    )


def test_register_and_fetch_metadata():
    registry = ModelRegistry()
    meta = _metadata()

    registry.register_metadata(meta)

    assert registry.get_metadata(meta.registry_key) == meta


def test_get_metadata_raises_for_unknown_key():
    registry = ModelRegistry()

    with pytest.raises(ModelNotFoundError):
        registry.get_metadata("nonexistent@1.0")


def test_register_adapter_requires_existing_metadata():
    registry = ModelRegistry()
    adapter = FakeAIModel(_metadata())

    with pytest.raises(ModelNotFoundError):
        registry.register_adapter("model-a@1.0", adapter)


def test_get_champion_returns_the_champion_status_model():
    registry = ModelRegistry()
    champion = _metadata(model_id="champ", status=ModelStatus.CHAMPION)
    challenger = _metadata(model_id="chal", status=ModelStatus.CHALLENGER)
    registry.register_metadata(champion)
    registry.register_metadata(challenger)

    result = registry.get_champion(TaskType.SEGMENTATION)

    assert result.model_id == "champ"


def test_get_champion_raises_when_none_exists():
    registry = ModelRegistry()
    registry.register_metadata(_metadata(status=ModelStatus.CHALLENGER))

    with pytest.raises(ModelNotFoundError):
        registry.get_champion(TaskType.SEGMENTATION)


def test_get_champion_raises_on_multiple_champions():
    """Registry integrity: at most one champion per task."""
    registry = ModelRegistry()
    registry.register_metadata(_metadata(model_id="a", status=ModelStatus.CHAMPION))
    registry.register_metadata(_metadata(model_id="b", status=ModelStatus.CHAMPION))

    with pytest.raises(ModelNotFoundError):
        registry.get_champion(TaskType.SEGMENTATION)


def test_list_challengers_filters_by_task_and_status():
    registry = ModelRegistry()
    registry.register_metadata(_metadata(model_id="a", status=ModelStatus.CHALLENGER))
    registry.register_metadata(_metadata(model_id="b", status=ModelStatus.CHAMPION))
    registry.register_metadata(
        _metadata(model_id="c", status=ModelStatus.CHALLENGER, task=TaskType.UPSCALING)
    )

    result = registry.list_challengers(TaskType.SEGMENTATION)

    assert [m.model_id for m in result] == ["a"]


def test_promote_demotes_previous_champion_to_retired():
    registry = ModelRegistry()
    old_champion = _metadata(model_id="old", status=ModelStatus.CHAMPION)
    challenger = _metadata(model_id="new", status=ModelStatus.CHALLENGER)
    registry.register_metadata(old_champion)
    registry.register_metadata(challenger)

    registry.promote(challenger.registry_key)

    assert registry.get_champion(TaskType.SEGMENTATION).model_id == "new"
    assert registry.get_metadata(old_champion.registry_key).status == ModelStatus.RETIRED


def test_promote_with_no_existing_champion_just_promotes():
    registry = ModelRegistry()
    challenger = _metadata(status=ModelStatus.CHALLENGER)
    registry.register_metadata(challenger)

    registry.promote(challenger.registry_key)

    assert registry.get_champion(TaskType.SEGMENTATION).model_id == challenger.model_id


def test_load_from_yaml_substitutes_environment_variables(tmp_path, monkeypatch):
    monkeypatch.setenv("TEST_WEIGHTS_PATH", "/env/resolved/path.pt")
    config_file = tmp_path / "models.yaml"
    config_file.write_text(
        """
models:
  - model_id: test-model
    version: "1.0"
    task_type: segmentation
    source: foundation
    architecture: test-arch
    weights_uri: "${TEST_WEIGHTS_PATH}"
    status: champion
"""
    )

    registry = ModelRegistry()
    registry.load_from_yaml(config_file)

    metadata = registry.get_metadata("test-model@1.0")
    assert metadata.weights_uri == "/env/resolved/path.pt"
    assert metadata.source == ModelSource.FOUNDATION
    assert metadata.status == ModelStatus.CHAMPION
