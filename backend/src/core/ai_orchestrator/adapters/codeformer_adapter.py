"""
CodeFormer adapter (face restoration with adjustable fidelity).

Model: sczhou/CodeFormer weights (codeformer.pth).
License: S-Lab License 1.0 (research + non-commercial by default -- verify
commercial terms before production use, same caveat as RMBG-2.0; record in
this model's `license` registry field).

Requires: torch, basicsr, facexlib, pillow, numpy. Unlike GFPGAN and
Real-ESRGAN, CodeFormer's official repo predates a single standardized pip
package -- several community packagings exist. This adapter targets the
common `basicsr`-based architecture loading pattern used by most of them;
verify the exact import path against whichever package is actually pinned
in requirements-worker.txt once one is selected.

Offers a `fidelity_weight` in [0, 1]: 0 favors quality/generation (may
diverge more from the original identity), 1 favors fidelity to the input.
"""

from typing import Any

from src.core.ai_orchestrator.abstractions import InferenceRequest
from src.core.ai_orchestrator.adapters.base_adapter import LazyLoadedAdapter


class CodeFormerAdapter(LazyLoadedAdapter):
    """Face restoration via CodeFormer.

    Expected `InferenceRequest.payload`:
        {"image_uri": str, "fidelity_weight": float (optional, default 0.5)}
    """

    def _load(self) -> Any:
        import torch
        from basicsr.utils.registry import ARCH_REGISTRY

        model = ARCH_REGISTRY.get("CodeFormer")(
            dim_embd=512,
            codebook_size=1024,
            n_head=8,
            n_layers=9,
            connect_list=["32", "64", "128", "256"],
        )
        device = "cuda" if torch.cuda.is_available() else "cpu"
        checkpoint = torch.load(self.metadata.weights_uri, map_location=device)
        model.load_state_dict(checkpoint["params_ema"])
        model.to(device)
        model.eval()
        return model

    def _run_inference(self, model: Any, request: InferenceRequest) -> tuple[Any, float]:
        import torch
        import numpy as np
        from PIL import Image
        from torchvision.transforms.functional import normalize

        device = next(model.parameters()).device
        image = np.array(Image.open(request.payload["image_uri"]).convert("RGB")).astype("float32") / 255.0
        fidelity_weight = request.payload.get("fidelity_weight", 0.5)

        tensor = torch.from_numpy(image.transpose(2, 0, 1)).unsqueeze(0).to(device)
        normalize(tensor, (0.5, 0.5, 0.5), (0.5, 0.5, 0.5), inplace=True)

        with torch.no_grad():
            output = model(tensor, w=fidelity_weight, adain=True)[0]

        # CodeFormer has no native confidence output; fidelity_weight itself
        # is a reasonable proxy for "how much we trust this is faithful to
        # the input" (as opposed to generated/hallucinated detail).
        confidence = fidelity_weight

        return {"output_shape": list(output.shape)}, confidence
