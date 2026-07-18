"""
Real-ESRGAN adapter (image upscaling).

Model: xinntao/Real-ESRGAN weights (e.g. RealESRGAN_x4plus.pth).
License: BSD-3-Clause.

Requires: torch, realesrgan, basicsr, pillow, numpy.
"""

from typing import Any

from src.core.ai_orchestrator.abstractions import InferenceRequest
from src.core.ai_orchestrator.adapters.base_adapter import LazyLoadedAdapter


class RealEsrganAdapter(LazyLoadedAdapter):
    """4x image upscaling via Real-ESRGAN.

    Expected `InferenceRequest.payload`: {"image_uri": str, "outscale": float (optional, default 4)}
    """

    def _load(self) -> Any:
        import torch
        from basicsr.archs.rrdbnet_arch import RRDBNet
        from realesrgan import RealESRGANer

        architecture = RRDBNet(
            num_in_ch=3, num_out_ch=3, num_feat=64, num_block=23, num_grow_ch=32, scale=4
        )
        return RealESRGANer(
            scale=4,
            model_path=self.metadata.weights_uri,
            model=architecture,
            tile=0,
            tile_pad=10,
            pre_pad=0,
            half=torch.cuda.is_available(),
        )

    def _run_inference(self, model: Any, request: InferenceRequest) -> tuple[Any, float]:
        import numpy as np
        from PIL import Image

        image = np.array(Image.open(request.payload["image_uri"]).convert("RGB"))
        outscale = request.payload.get("outscale", 4)

        output, _ = model.enhance(image, outscale=outscale)

        # Real-ESRGAN has no native confidence score -- upscaling is
        # deterministic given the input, so confidence is reported as 1.0
        # (the circuit breaker's low-confidence path is not a meaningful
        # failure mode for this model; only outright inference errors are).
        return {"output_shape": list(output.shape)}, 1.0
