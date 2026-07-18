"""
SDXL adapter (background generation).

Model: stabilityai/stable-diffusion-xl-base-1.0 (+ inpaint variant), via
Hugging Face `diffusers`.
License: CreativeML Open RAIL++-M -- permissive but with use-based
restrictions (see the license text for prohibited use cases); record
license acceptance in deployment docs, not just registry metadata.

Requires: torch, diffusers, transformers, accelerate, pillow.

Used for "Generate": replacing a removed background with an AI-generated
one from a text prompt. Uses the inpainting variant so the foreground
subject (masked out) is preserved exactly while only the background region
is generated -- a plain txt2img pipeline would regenerate the whole image.
"""

from typing import Any

from src.core.ai_orchestrator.abstractions import InferenceRequest
from src.core.ai_orchestrator.adapters.base_adapter import LazyLoadedAdapter


class SdxlAdapter(LazyLoadedAdapter):
    """Background generation via SDXL inpainting.

    Expected `InferenceRequest.payload`:
        {"image_uri": str, "mask_uri": str, "prompt": str,
         "negative_prompt": str (optional), "num_inference_steps": int (optional, default 30)}
    `mask_uri`: white = region to generate (i.e. the background, with the
    subject masked black to preserve it).
    """

    def _load(self) -> Any:
        import torch
        from diffusers import StableDiffusionXLInpaintPipeline

        pipeline = StableDiffusionXLInpaintPipeline.from_pretrained(
            self.metadata.weights_uri,
            torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
        )
        pipeline.to("cuda" if torch.cuda.is_available() else "cpu")
        return pipeline

    def _run_inference(self, model: Any, request: InferenceRequest) -> tuple[Any, float]:
        from PIL import Image

        image = Image.open(request.payload["image_uri"]).convert("RGB")
        mask = Image.open(request.payload["mask_uri"]).convert("L")

        result = model(
            prompt=request.payload["prompt"],
            negative_prompt=request.payload.get("negative_prompt"),
            image=image,
            mask_image=mask,
            num_inference_steps=request.payload.get("num_inference_steps", 30),
        )

        generated_image = result.images[0]

        # `diffusers` exposes an optional NSFW/safety-checker flag per image
        # rather than a quality confidence score; treat a flagged image as
        # zero-confidence so it never silently reaches a user, and an
        # unflagged one as a fixed high confidence (generation quality
        # itself isn't self-assessed by the model).
        nsfw_flagged = getattr(result, "nsfw_content_detected", [False])[0]
        confidence = 0.0 if nsfw_flagged else 0.9

        return {"output_size": generated_image.size}, confidence
