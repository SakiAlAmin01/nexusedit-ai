"""
Custom model adapter.

Loads a proprietary checkpoint produced by `training_orchestrator.py`'s
`Trainer.train()` output. Unlike the foundation-model adapters (one file
per named third-party model, each with its own library-specific loading
code), a single generic adapter suffices here because every custom model
in the registry shares one export format: a TorchScript-traced module,
regardless of its original architecture. This is a deliberate constraint
on `Trainer` implementations (see `training_orchestrator.py`'s module
README section) that keeps serving code architecture-agnostic even as the
set of custom models grows.
"""

from typing import Any

from src.core.ai_orchestrator.abstractions import InferenceRequest
from src.core.ai_orchestrator.adapters.base_adapter import LazyLoadedAdapter


class CustomModelAdapter(LazyLoadedAdapter):
    """Serves any custom-trained model exported as a TorchScript module.

    Expected `InferenceRequest.payload`: {"input_tensor_uri": str} -- a
    pre-processed tensor reference. Pre/post-processing is intentionally
    NOT handled here: it's task-specific and belongs in the application
    layer's use case (`application/images/` once Phase 3 builds it), so
    this adapter's contract stays identical no matter what custom model a
    given task's champion currently is.
    """

    def _load(self) -> Any:
        import torch

        device = "cuda" if torch.cuda.is_available() else "cpu"
        model = torch.jit.load(self.metadata.weights_uri, map_location=device)
        model.eval()
        return model

    def _run_inference(self, model: Any, request: InferenceRequest) -> tuple[Any, float]:
        import torch

        device = next(model.parameters()).device
        input_tensor = torch.load(request.payload["input_tensor_uri"], map_location=device)

        with torch.no_grad():
            output = model(input_tensor)

        # Custom models are expected to output (prediction, confidence) as
        # a 2-tuple per this platform's training convention -- enforced by
        # the training pipeline's export step, not re-validated per call
        # for latency reasons. A model that doesn't follow this convention
        # will raise here, which the base class correctly surfaces as a
        # ModelInferenceError (a real signal something is misconfigured,
        # not something to silently paper over).
        prediction, confidence = output
        return prediction, float(confidence)
