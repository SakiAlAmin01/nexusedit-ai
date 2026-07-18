"""
SAM 2 adapter (Meta, Segment Anything 2).

Model: facebookresearch/sam2 checkpoints (e.g. sam2.1_hiera_large.pt).
License: Apache 2.0 -- commercially permissive.

Requires: torch, sam2 (pip install "sam2" or from source per Meta's repo),
pillow, numpy.

Used for promptable segmentation -- point/box-guided cutouts, as the
heavier refinement stage in a cascade behind a lightweight detector (see
`router.py`'s CascadePipeline and Grounding DINO's role as the detector
stage below). Real integration code per Meta's documented usage; not
executed in this sandbox.
"""

from typing import Any

from src.core.ai_orchestrator.abstractions import InferenceRequest
from src.core.ai_orchestrator.adapters.base_adapter import LazyLoadedAdapter


class Sam2Adapter(LazyLoadedAdapter):
    """Promptable segmentation via Meta's SAM 2.

    Expected `InferenceRequest.payload`:
        {"image_uri": str, "point_coords": list[[x, y]], "point_labels": list[int]}
    `point_labels` uses SAM's convention: 1 = foreground point, 0 = background point.
    """

    def _load(self) -> Any:
        from sam2.build_sam import build_sam2
        from sam2.sam2_image_predictor import SAM2ImagePredictor

        # weights_uri is expected to encode "<config_name>|<checkpoint_path>"
        # since SAM 2 needs both a config and a checkpoint -- kept as one
        # environment-driven string per Prompt 06's configurability mandate
        # rather than adding a second env var per model.
        config_name, checkpoint_path = self.metadata.weights_uri.split("|", maxsplit=1)
        sam2_model = build_sam2(config_name, checkpoint_path)
        return SAM2ImagePredictor(sam2_model)

    def _run_inference(self, model: Any, request: InferenceRequest) -> tuple[Any, float]:
        import numpy as np
        from PIL import Image

        image = np.array(Image.open(request.payload["image_uri"]).convert("RGB"))
        point_coords = np.array(request.payload["point_coords"])
        point_labels = np.array(request.payload["point_labels"])

        model.set_image(image)
        masks, scores, _ = model.predict(
            point_coords=point_coords, point_labels=point_labels, multimask_output=True
        )

        best_index = int(scores.argmax())
        best_mask = masks[best_index]
        # SAM 2 natively returns a per-mask IoU-prediction score -- unlike
        # RMBG-2.0, this is a real calibrated confidence, not a derived proxy.
        confidence = float(scores[best_index])

        return {"mask_shape": list(best_mask.shape)}, confidence
