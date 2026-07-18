"""
LaMa adapter (large-mask inpainting).

Model: saic-mdal/lama, wrapped via the `simple-lama-inpainting` pip package
for a stable, minimal API surface.
License: Apache 2.0.

Requires: torch, simple-lama-inpainting, pillow.

Used for object removal and background-hole-filling after subject cutout
(e.g. removing a distracting background object before regenerating the
background with SDXL).
"""

from typing import Any

from src.core.ai_orchestrator.abstractions import InferenceRequest
from src.core.ai_orchestrator.adapters.base_adapter import LazyLoadedAdapter


class LamaAdapter(LazyLoadedAdapter):
    """Inpainting via LaMa.

    Expected `InferenceRequest.payload`: {"image_uri": str, "mask_uri": str}
    (`mask_uri`: a single-channel image where white = region to inpaint).
    """

    def _load(self) -> Any:
        from simple_lama_inpainting import SimpleLama

        # SimpleLama downloads/loads its own bundled checkpoint by default;
        # weights_uri is passed through for the environments where a
        # self-hosted checkpoint mirror is required (air-gapped deployments).
        return SimpleLama(device=self.metadata.weights_uri or None)

    def _run_inference(self, model: Any, request: InferenceRequest) -> tuple[Any, float]:
        from PIL import Image

        image = Image.open(request.payload["image_uri"]).convert("RGB")
        mask = Image.open(request.payload["mask_uri"]).convert("L")

        result = model(image, mask)

        # Deterministic given input; no native confidence score.
        return {"output_size": result.size}, 1.0
