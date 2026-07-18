"""
Sanitization Engine.

Per Prompt 06 Part 3 (3.2.A): before any raw data enters the pipeline,
automated checks catch blurry/corrupted/low-resolution images and
duplicates. Unlike the AI adapters, blur detection and perceptual hashing
are classical image-processing algorithms (PIL/numpy), not deep learning --
genuinely executable and verified in this sandbox, not just written.
"""

from dataclasses import dataclass
from typing import Protocol

import numpy as np
from PIL import Image


class PrivacyScrubber(Protocol):
    """Interface for redacting PII (faces, license plates) before an image
    enters the training corpus, per Prompt 06 3.2.A.

    Real face/plate detection needs a model (Grounding DINO's zero-shot
    detection with a prompt like "face. license plate." is the natural fit
    among the adapters already built — see `core/ai_orchestrator/adapters/grounding_dino_adapter.py`),
    which this sandbox can't execute (no GPU/weights). `NoOpPrivacyScrubber`
    below is an honest default — it does nothing rather than pretending to
    scrub PII it isn't actually detecting. Wire a real
    `GroundingDinoPrivacyScrubber` in Phase 7 once adapters run for real.
    """

    def scrub(self, image_path: str) -> str:
        """Returns a path to a privacy-scrubbed copy of the image (or the
        original path if scrubbing wasn't needed)."""
        ...


class NoOpPrivacyScrubber:
    """Default PrivacyScrubber that performs no redaction.

    Explicit and honest rather than silently absent: `SanitizationEngine`
    always calls a scrubber, so swapping in a real implementation later is
    a one-line change, not a new code path to remember to wire in.
    """

    def scrub(self, image_path: str) -> str:
        return image_path


@dataclass(frozen=True, slots=True)
class SanitizationResult:
    """Outcome of running one image through the sanitization checks.

    Attributes:
        is_acceptable: True only if every check passed.
        blur_score: Laplacian variance -- higher means sharper. Below the
            configured threshold indicates likely blur.
        perceptual_hash: A 64-bit average-hash, as a hex string, for
            duplicate detection against the rest of the corpus.
        width: Image width in pixels.
        height: Image height in pixels.
        rejection_reasons: Empty if acceptable; otherwise every check that failed.
    """

    is_acceptable: bool
    blur_score: float
    perceptual_hash: str
    width: int
    height: int
    rejection_reasons: list[str]


@dataclass(frozen=True, slots=True)
class SanitizationConfig:
    """Attributes:
    min_blur_score: Minimum acceptable Laplacian variance. Below this, an
        image is considered too blurry to be useful training data.
    min_width: Minimum acceptable width in pixels.
    min_height: Minimum acceptable height in pixels.
    hamming_distance_duplicate_threshold: Two perceptual hashes with a
        Hamming distance at or below this are considered near-duplicates.
    """

    min_blur_score: float = 100.0
    min_width: int = 256
    min_height: int = 256
    hamming_distance_duplicate_threshold: int = 5


class SanitizationEngine:
    """Runs automated quality and duplication checks on raw candidate images."""

    def __init__(
        self, config: SanitizationConfig | None = None, privacy_scrubber: PrivacyScrubber | None = None
    ) -> None:
        self._config = config or SanitizationConfig()
        self._privacy_scrubber = privacy_scrubber or NoOpPrivacyScrubber()

    def check(self, image_path: str) -> SanitizationResult:
        """Runs every sanitization check against a single image file.

        Privacy scrubbing runs first — quality/dedup checks then operate on
        the (possibly redacted) scrubbed copy, so a face-blurred region
        never accidentally influences the blur-detection score in a way
        that makes an otherwise-sharp image look artificially blurry
        without the caller understanding why.

        Args:
            image_path: Path to the image file to check.

        Returns:
            The full SanitizationResult, including whether it passed and why not if it didn't.
        """
        scrubbed_path = self._privacy_scrubber.scrub(image_path)

        with Image.open(scrubbed_path) as img:
            width, height = img.size
            grayscale = np.array(img.convert("L"), dtype=np.float64)

        blur_score = self._laplacian_variance(grayscale)
        phash = self._average_hash(grayscale)

        reasons = []
        if width < self._config.min_width or height < self._config.min_height:
            reasons.append(
                f"resolution {width}x{height} below minimum "
                f"{self._config.min_width}x{self._config.min_height}"
            )
        if blur_score < self._config.min_blur_score:
            reasons.append(f"blur score {blur_score:.1f} below minimum {self._config.min_blur_score}")

        return SanitizationResult(
            is_acceptable=not reasons,
            blur_score=blur_score,
            perceptual_hash=phash,
            width=width,
            height=height,
            rejection_reasons=reasons,
        )

    def is_duplicate_of(self, hash_a: str, hash_b: str) -> bool:
        """Checks whether two perceptual hashes represent near-duplicate images.

        Args:
            hash_a: A hex-string perceptual hash from `check()`.
            hash_b: Another hex-string perceptual hash to compare against.

        Returns:
            True if their Hamming distance is within the configured duplicate threshold.
        """
        distance = self._hamming_distance(hash_a, hash_b)
        return distance <= self._config.hamming_distance_duplicate_threshold

    @staticmethod
    def _laplacian_variance(grayscale: np.ndarray) -> float:
        """Computes the variance of the Laplacian -- a standard, well-understood blur metric.

        A sharp image has strong edges (high-frequency content), producing
        a high-variance Laplacian response; a blurry image's edges are
        smoothed out, producing a low-variance response. Implemented as a
        direct 3x3 convolution via numpy so this has zero dependency beyond
        PIL/numpy (no OpenCV/scipy needed for one small kernel).

        Args:
            grayscale: A 2D numpy array of grayscale pixel values.

        Returns:
            The Laplacian response's variance.
        """
        kernel = np.array([[0, 1, 0], [1, -4, 1], [0, 1, 0]], dtype=np.float64)
        padded = np.pad(grayscale, 1, mode="edge")
        response = np.zeros_like(grayscale)
        for dy in range(3):
            for dx in range(3):
                weight = kernel[dy, dx]
                if weight == 0:
                    continue
                response += weight * padded[dy : dy + grayscale.shape[0], dx : dx + grayscale.shape[1]]
        return float(response.var())

    @staticmethod
    def _average_hash(grayscale: np.ndarray, hash_size: int = 8) -> str:
        """Computes a perceptual average-hash for duplicate detection.

        Standard "aHash" algorithm: downscale to a tiny thumbnail, threshold
        each pixel against the mean, pack the bits into a hex string. Two
        images that look visually similar (even after re-compression,
        minor crops, or resizing) produce hashes with a small Hamming
        distance -- unlike a cryptographic hash, which would differ
        completely for even a one-pixel change.

        Args:
            grayscale: A 2D numpy array of grayscale pixel values.
            hash_size: The thumbnail side length; 8 (-> 64 bits) is the
                standard aHash size, a good balance of sensitivity vs. false positives.

        Returns:
            The hash as a zero-padded hex string.
        """
        thumbnail = Image.fromarray(grayscale.astype(np.uint8)).resize(
            (hash_size, hash_size), Image.Resampling.LANCZOS
        )
        pixels = np.array(thumbnail, dtype=np.float64)
        mean = pixels.mean()
        bits = (pixels > mean).flatten()
        value = 0
        for bit in bits:
            value = (value << 1) | int(bit)
        return format(value, f"0{hash_size * hash_size // 4}x")

    @staticmethod
    def _hamming_distance(hash_a: str, hash_b: str) -> int:
        """Counts differing bits between two equal-length hex hash strings."""
        int_a, int_b = int(hash_a, 16), int(hash_b, 16)
        return bin(int_a ^ int_b).count("1")
