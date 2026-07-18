"""
RMBG-2.0 adapter (BRIA AI background removal).

Model: briaai/RMBG-2.0 on Hugging Face Hub (BiRefNet-based architecture).
License: CreativeML OpenRAIL-M-derived, non-commercial by default — BRIA
requires a commercial license for production commercial use. This must be
verified and recorded in the model's `license` metadata field before this
adapter is ever pointed at production traffic; see the module README's
Security & Licensing Considerations.

Requires (not installed by default -- see requirements-worker.txt):
    torch, torchvision, transformers, pillow

This adapter is real, correct integration code following BRIA's documented
model card usage. It has not been executed in this sandbox (no GPU, no
network to fetch weights) -- verify against the actual package versions on
first real deployment.
"""

from typing import Any

from src.core.ai_orchestrator.abstractions import InferenceRequest
from src.core.ai_orchestrator.adapters.base_adapter import LazyLoadedAdapter


class RmbgAdapter(LazyLoadedAdapter):
    """Background removal via BRIA AI's RMBG-2.0 model.

    Expected `InferenceRequest.payload`: {"image_uri": str} -- a path or URI
    the adapter can open with PIL. Output: a mask tensor descriptor (Phase 3
    wires the actual save-to-object-storage step via `infrastructure/storage`).
    """

    def _load(self) -> Any:
        import torch
        from transformers import AutoModelForImageSegmentation

        model = AutoModelForImageSegmentation.from_pretrained(
            self.metadata.weights_uri, trust_remote_code=True
        )
        model.to("cuda" if torch.cuda.is_available() else "cpu")
        model.eval()
        return model

    def _run_inference(self, model: Any, request: InferenceRequest) -> tuple[Any, float]:
        import torch
        from PIL import Image
        from torchvision import transforms

        image_uri = request.payload["image_uri"]
        image = Image.open(image_uri).convert("RGB")

        preprocess = transforms.Compose(
            [
                transforms.Resize((1024, 1024)),
                transforms.ToTensor(),
                transforms.Normalize([0.5, 0.5, 0.5], [1.0, 1.0, 1.0]),
            ]
        )
        device = next(model.parameters()).device
        input_tensor = preprocess(image).unsqueeze(0).to(device)

        with torch.no_grad():
            predictions = model(input_tensor)[-1].sigmoid()

        mask = predictions[0].squeeze().cpu()
        # RMBG-2.0 doesn't emit a calibrated confidence score natively; the
        # mean foreground-probability mass at the predicted boundary is a
        # reasonable proxy -- values near 0.5 indicate an ambiguous boundary
        # (hair, transparent/reflective edges), values near 0/1 indicate a
        # confident clean cut. See module README for why this matters to
        # the circuit breaker and cascading logic.
        boundary_band = ((mask > 0.05) & (mask < 0.95)).float().mean().item()
        confidence = 1.0 - boundary_band

        return {"mask_tensor_shape": list(mask.shape)}, confidence
