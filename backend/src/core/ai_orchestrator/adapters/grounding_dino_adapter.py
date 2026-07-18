"""
Grounding DINO adapter (zero-shot, text-prompted object detection).

Model: IDEA-Research/grounding-dino-tiny (via Hugging Face transformers).
License: Apache 2.0.

Requires: torch, transformers, pillow.

Serves as the lightweight first stage in a detection -> segmentation
cascade (Prompt 06, 1.3.A example): detect candidate regions from a text
prompt cheaply here, hand off bounding boxes to SAM 2 for pixel-accurate
masks only when needed. See `router.py`'s `CascadeStage`.
"""

from typing import Any

from src.core.ai_orchestrator.abstractions import InferenceRequest
from src.core.ai_orchestrator.adapters.base_adapter import LazyLoadedAdapter


class GroundingDinoAdapter(LazyLoadedAdapter):
    """Zero-shot object detection via Grounding DINO.

    Expected `InferenceRequest.payload`: {"image_uri": str, "text_prompt": str}
    (e.g. "person. dog." -- period-separated phrases, per Grounding DINO's convention).
    """

    def _load(self) -> Any:
        import torch
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

        processor = AutoProcessor.from_pretrained(self.metadata.weights_uri)
        model = AutoModelForZeroShotObjectDetection.from_pretrained(self.metadata.weights_uri)
        model.to("cuda" if torch.cuda.is_available() else "cpu")
        model.eval()
        return {"processor": processor, "model": model}

    def _run_inference(self, model: Any, request: InferenceRequest) -> tuple[Any, float]:
        import torch
        from PIL import Image

        processor = model["processor"]
        detector = model["model"]
        device = next(detector.parameters()).device

        image = Image.open(request.payload["image_uri"]).convert("RGB")
        text_prompt = request.payload["text_prompt"]

        inputs = processor(images=image, text=text_prompt, return_tensors="pt").to(device)
        with torch.no_grad():
            outputs = detector(**inputs)

        results = processor.post_process_grounded_object_detection(
            outputs,
            inputs["input_ids"],
            box_threshold=0.35,
            text_threshold=0.25,
            target_sizes=[image.size[::-1]],
        )[0]

        if len(results["scores"]) == 0:
            return {"boxes": []}, 0.0

        confidence = float(results["scores"].max().item())
        boxes = results["boxes"].tolist()

        return {"boxes": boxes, "labels": results["labels"]}, confidence
