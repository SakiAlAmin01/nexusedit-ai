"""
Unit tests for src.core.ai_orchestrator.dag_pipeline.
"""

from src.core.ai_orchestrator.abstractions import InferenceRequest, ModelMetadata, ModelSource, ModelStatus, TaskType
from src.core.ai_orchestrator.dag_pipeline import DAGPipeline, DAGStep, passthrough_context_builder
from src.core.ai_orchestrator.registry import ModelRegistry
from tests.unit.ai_orchestrator.fakes import FakeAIModel


def _meta(model_id: str, task: TaskType) -> ModelMetadata:
    return ModelMetadata(
        model_id=model_id,
        version="1.0",
        task_type=task,
        source=ModelSource.FOUNDATION,
        architecture="test",
        weights_uri="/fake",
        status=ModelStatus.CHAMPION,
    )


async def test_dag_pipeline_passes_context_between_steps():
    """The detect step's output box should reach the segment step's payload --
    proving real inter-step context passing, not just independent calls."""
    registry = ModelRegistry()
    detect_meta = _meta("detector", TaskType.OBJECT_DETECTION)
    segment_meta = _meta("segmenter", TaskType.SEGMENTATION)
    registry.register_metadata(detect_meta)
    registry.register_metadata(segment_meta)

    detector = FakeAIModel(detect_meta, confidence=0.9)
    segmenter = FakeAIModel(segment_meta, confidence=0.95)
    registry.register_adapter(detect_meta.registry_key, detector)
    registry.register_adapter(segment_meta.registry_key, segmenter)

    captured_segment_payload = {}

    def build_segment_payload(previous_result, context):
        # Real dependency: this step's payload is built FROM the previous
        # step's actual output, not just the original request.
        box = previous_result.output["echo"]["image_uri"]
        payload = {"image_uri": box, "from_detection": True}
        captured_segment_payload.update(payload)
        return payload

    pipeline = DAGPipeline(
        registry,
        [
            DAGStep("detect", TaskType.OBJECT_DETECTION, detect_meta.registry_key, passthrough_context_builder()),
            DAGStep("segment", TaskType.SEGMENTATION, segment_meta.registry_key, build_segment_payload),
        ],
    )

    request = InferenceRequest(task_type=TaskType.OBJECT_DETECTION, payload={"image_uri": "photo.png"})
    result = await pipeline.run(request)

    assert result.model_id == "segmenter"
    assert captured_segment_payload["from_detection"] is True
    assert captured_segment_payload["image_uri"] == "photo.png"


async def test_dag_pipeline_trace_records_every_step():
    registry = ModelRegistry()
    meta_a = _meta("step-a", TaskType.OBJECT_DETECTION)
    meta_b = _meta("step-b", TaskType.SEGMENTATION)
    registry.register_metadata(meta_a)
    registry.register_metadata(meta_b)
    registry.register_adapter(meta_a.registry_key, FakeAIModel(meta_a, confidence=0.8))
    registry.register_adapter(meta_b.registry_key, FakeAIModel(meta_b, confidence=0.9))

    pipeline = DAGPipeline(
        registry,
        [
            DAGStep("a", TaskType.OBJECT_DETECTION, meta_a.registry_key, passthrough_context_builder()),
            DAGStep("b", TaskType.SEGMENTATION, meta_b.registry_key, passthrough_context_builder()),
        ],
    )

    request = InferenceRequest(task_type=TaskType.OBJECT_DETECTION, payload={"image_uri": "x.png"})
    result = await pipeline.run_with_trace(request)

    assert [t.name for t in result.trace] == ["a", "b"]
    assert result.trace[0].confidence == 0.8
    assert result.trace[1].confidence == 0.9
    assert "a" in result.context
    assert "b" in result.context


def test_dag_pipeline_rejects_empty_steps():
    import pytest

    with pytest.raises(ValueError):
        DAGPipeline(ModelRegistry(), [])
