"""
ControlNet adapter (structurally-guided generation).

Model: diffusers/controlnet-canny-sdxl-1.0 (or depth/pose variants), via
Hugging Face `diffusers`, composed with the SDXL base pipeline.
License: Apache 2.0 (ControlNet weights) -- the composed SDXL base model's
license (CreativeML Open RAIL++-M) still applies to the overall pipeline.

Requires: torch, diffusers, transformers, accelerate, opencv-python, pillow.

Used when background generation needs to respect structure from the
original image (e.g. preserving a floor line or horizon so a generated
background doesn't look physically inconsistent with the preserved
foreground subject) -- a refinement `SdxlAdapter` alone can't guarantee.
"""

from typing import Any

from src.core.ai_orchestrator.abstractions import InferenceRequest
from src.core.ai_orchestrator.adapters.base_adapter import LazyLoadedAdapter


class ControlNetAdapter(LazyLoadedAdapter):
    """Structurally-guided generation via SDXL + ControlNet (canny-edge conditioning).

    Expected `InferenceRequest.payload`:
        {"image_uri": str, "prompt": str, "negative_prompt": str (optional),
         "controlnet_conditioning_scale": float (optional, default 0.5)}

    `weights_uri` is expected to encode "<sdxl_base_uri>|<controlnet_uri>"
    since this adapter composes two model weights, same pattern as SAM 2's
    config+checkpoint pairing.
    """

    def _load(self) -> Any:
        import torch
        from diffusers import ControlNetModel, StableDiffusionXLControlNetPipeline

        base_uri, controlnet_uri = self.metadata.weights_uri.split("|", maxsplit=1)
        dtype = torch.float16 if torch.cuda.is_available() else torch.float32

        controlnet = ControlNetModel.from_pretrained(controlnet_uri, torch_dtype=dtype)
        pipeline = StableDiffusionXLControlNetPipeline.from_pretrained(
            base_uri, controlnet=controlnet, torch_dtype=dtype
        )
        pipeline.to("cuda" if torch.cuda.is_available() else "cpu")
        return pipeline

    def _run_inference(self, model: Any, request: InferenceRequest) -> tuple[Any, float]:
        import cv2
        import numpy as np
        from PIL import Image

        source_image = Image.open(request.payload["image_uri"]).convert("RGB")
        edges = cv2.Canny(np.array(source_image), 100, 200)
        control_image = Image.fromarray(np.stack([edges] * 3, axis=-1))

        result = model(
            prompt=request.payload["prompt"],
            negative_prompt=request.payload.get("negative_prompt"),
            image=control_image,
            controlnet_conditioning_scale=request.payload.get("controlnet_conditioning_scale", 0.5),
        )

        generated_image = result.images[0]
        nsfw_flagged = getattr(result, "nsfw_content_detected", [False])[0]
        confidence = 0.0 if nsfw_flagged else 0.9

        return {"output_size": generated_image.size}, confidence
