"""
Request analysis.

Per Prompt 06 Part 2 (2.2.A, "Request Analysis"): before routing, the
gateway extracts metadata about the input so routing heuristics have
something real to act on, rather than routing blind. This is real,
executable code (PIL/numpy, no GPU) -- unlike the model adapters, there's no
reason this can't run and be tested in any environment.
"""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class RequestComplexity:
    """A cheap, pre-inference estimate of how demanding a request is likely to be.

    Attributes:
        pixel_count: width * height, a simple proxy for raw compute cost.
        megapixels: pixel_count in millions, for human-readable thresholds.
        aspect_ratio: width / height.
        is_high_resolution: True above a fixed megapixel threshold -- large
            enough that a "latency-first" policy should probably prefer a
            lighter model or downscale first (the downscale decision itself
            belongs to a future image-preprocessing step, not this analyzer).
    """

    pixel_count: int
    megapixels: float
    aspect_ratio: float
    is_high_resolution: bool


_HIGH_RESOLUTION_MEGAPIXEL_THRESHOLD = 8.0


def analyze_image_dimensions(width: int, height: int) -> RequestComplexity:
    """Computes a cheap complexity estimate from raw image dimensions.

    Args:
        width: Image width in pixels.
        height: Image height in pixels.

    Returns:
        A RequestComplexity summarizing this input's rough cost profile.

    Raises:
        ValueError: If width or height is non-positive.
    """
    if width <= 0 or height <= 0:
        raise ValueError(f"Invalid dimensions: {width}x{height}")

    pixel_count = width * height
    megapixels = pixel_count / 1_000_000
    return RequestComplexity(
        pixel_count=pixel_count,
        megapixels=megapixels,
        aspect_ratio=width / height,
        is_high_resolution=megapixels >= _HIGH_RESOLUTION_MEGAPIXEL_THRESHOLD,
    )


def analyze_image_file(path_or_uri: str) -> RequestComplexity:
    """Opens an image file and computes its complexity estimate.

    Uses PIL's lazy header-only read (`Image.open` doesn't decode full pixel
    data until you access it), so this is cheap even for large files --
    appropriate for a pre-routing check that must not itself become the
    bottleneck it's trying to route around.

    Args:
        path_or_uri: A local filesystem path or any URI PIL can open
            (network URIs require the caller to have already downloaded to
            a local path or file-like object -- PIL itself doesn't fetch
            over HTTP).

    Returns:
        A RequestComplexity for this image.

    Raises:
        OSError: If the file can't be opened or isn't a valid image (PIL's
            native exception -- deliberately not wrapped, since this is a
            precondition failure the caller should handle explicitly).
    """
    from PIL import Image

    with Image.open(path_or_uri) as img:
        width, height = img.size
    return analyze_image_dimensions(width, height)


def extract_payload_metadata(payload: dict[str, Any]) -> dict[str, Any]:
    """Extracts whatever routing-relevant metadata a request payload already carries.

    Per Prompt 06 Part 2 (2.2.A): "extracts metadata (format, dimensions,
    content complexity)." Payloads are adapter-specific (see each adapter's
    docstring), so this pulls out only the commonly-present, well-known
    keys rather than assuming a fixed schema -- new adapters can add new
    payload keys without this function needing to change.

    Args:
        payload: An `InferenceRequest.payload` dict.

    Returns:
        A dict of whatever metadata keys were present, e.g.
        {"has_prompt": True, "prompt_length": 42}. Empty dict if nothing
        recognized is present.
    """
    metadata: dict[str, Any] = {}
    if "prompt" in payload:
        metadata["has_prompt"] = True
        metadata["prompt_length"] = len(payload["prompt"])
    if "point_coords" in payload:
        metadata["point_count"] = len(payload["point_coords"])
    return metadata
