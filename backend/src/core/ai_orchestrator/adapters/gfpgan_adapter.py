"""
GFPGAN adapter (face restoration).

Model: TencentARC/GFPGAN weights (e.g. GFPGANv1.4.pth).
License: Apache 2.0.

Requires: torch, gfpgan, basicsr, facexlib, pillow, numpy.
"""

from typing import Any

from src.core.ai_orchestrator.abstractions import InferenceRequest
from src.core.ai_orchestrator.adapters.base_adapter import LazyLoadedAdapter


class GfpganAdapter(LazyLoadedAdapter):
    """Face restoration/enhancement via GFPGAN.

    Expected `InferenceRequest.payload`: {"image_uri": str}
    """

    def _load(self) -> Any:
        from gfpgan import GFPGANer

        return GFPGANer(
            model_path=self.metadata.weights_uri,
            upscale=2,
            arch="clean",
            channel_multiplier=2,
        )

    def _run_inference(self, model: Any, request: InferenceRequest) -> tuple[Any, float]:
        import numpy as np
        from PIL import Image

        image = np.array(Image.open(request.payload["image_uri"]).convert("RGB"))

        _, restored_faces, restored_image = model.enhance(
            image, has_aligned=False, only_center_face=False, paste_back=True
        )

        # Confidence proxied by how many faces were found and restored; an
        # image with zero detected faces isn't a failure, but it does mean
        # this model had nothing useful to contribute -- surfacing that as
        # lower confidence lets the router/cascade logic treat "no faces
        # found" differently from "found and confidently restored a face."
        confidence = 1.0 if restored_faces else 0.3

        return {"faces_restored": len(restored_faces), "output_shape": list(restored_image.shape)}, confidence
