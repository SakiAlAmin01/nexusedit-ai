"""
Unit tests for src.core.ai_orchestrator.dataset.sanitization.

Uses real, generated PNG images (sharp vs. blurred, identical vs. different)
so blur detection and perceptual hashing are exercised against real pixel
data, not mocks -- these algorithms don't need a GPU to be genuinely tested.
"""

import numpy as np
from PIL import Image, ImageFilter

from src.core.ai_orchestrator.dataset.sanitization import SanitizationConfig, SanitizationEngine


def _make_sharp_checkerboard(path: str, size: int = 512) -> None:
    """A high-frequency checkerboard pattern -- should score as sharp (high blur_score)."""
    arr = np.zeros((size, size), dtype=np.uint8)
    block = 8
    for y in range(0, size, block):
        for x in range(0, size, block):
            if ((x // block) + (y // block)) % 2 == 0:
                arr[y : y + block, x : x + block] = 255
    Image.fromarray(arr).convert("RGB").save(path)


def _make_blurred_version(source_path: str, dest_path: str) -> None:
    """Heavily blurs an existing image -- should score as blurry (low blur_score)."""
    with Image.open(source_path) as img:
        blurred = img.filter(ImageFilter.GaussianBlur(radius=12))
        blurred.save(dest_path)


def _make_flat_gray(path: str, size: int = 512) -> None:
    """A completely flat image -- the degenerate "maximally blurry" case."""
    Image.new("RGB", (size, size), color=(128, 128, 128)).save(path)


def test_sharp_image_passes_blur_check(tmp_path):
    sharp_path = str(tmp_path / "sharp.png")
    _make_sharp_checkerboard(sharp_path)

    engine = SanitizationEngine()
    result = engine.check(sharp_path)

    assert result.is_acceptable is True
    assert result.blur_score > 100.0


def test_blurred_image_fails_blur_check(tmp_path):
    sharp_path = str(tmp_path / "sharp.png")
    blurred_path = str(tmp_path / "blurred.png")
    _make_sharp_checkerboard(sharp_path)
    _make_blurred_version(sharp_path, blurred_path)

    engine = SanitizationEngine()
    sharp_result = engine.check(sharp_path)
    blurred_result = engine.check(blurred_path)

    # The real point of this test: blur detection must actually rank the
    # blurred version as less sharp than its own sharp source.
    assert blurred_result.blur_score < sharp_result.blur_score


def test_flat_image_is_rejected_as_blurry(tmp_path):
    flat_path = str(tmp_path / "flat.png")
    _make_flat_gray(flat_path)

    engine = SanitizationEngine(SanitizationConfig(min_blur_score=1.0))
    result = engine.check(flat_path)

    assert result.is_acceptable is False
    assert any("blur" in reason for reason in result.rejection_reasons)


def test_low_resolution_image_is_rejected(tmp_path):
    tiny_path = str(tmp_path / "tiny.png")
    _make_sharp_checkerboard(tiny_path, size=64)

    engine = SanitizationEngine(SanitizationConfig(min_width=256, min_height=256, min_blur_score=0))
    result = engine.check(tiny_path)

    assert result.is_acceptable is False
    assert any("resolution" in reason for reason in result.rejection_reasons)


def test_identical_images_produce_identical_hashes(tmp_path):
    path_a = str(tmp_path / "a.png")
    path_b = str(tmp_path / "b.png")
    _make_sharp_checkerboard(path_a)
    _make_sharp_checkerboard(path_b)  # same generation logic -> pixel-identical

    engine = SanitizationEngine()
    result_a = engine.check(path_a)
    result_b = engine.check(path_b)

    assert engine.is_duplicate_of(result_a.perceptual_hash, result_b.perceptual_hash) is True


def test_very_different_images_are_not_duplicates(tmp_path):
    checkerboard_path = str(tmp_path / "checkerboard.png")
    flat_path = str(tmp_path / "flat.png")
    _make_sharp_checkerboard(checkerboard_path)
    _make_flat_gray(flat_path)

    engine = SanitizationEngine()
    result_a = engine.check(checkerboard_path)
    result_b = engine.check(flat_path)

    assert engine.is_duplicate_of(result_a.perceptual_hash, result_b.perceptual_hash) is False


def test_slightly_modified_image_is_still_detected_as_a_near_duplicate(tmp_path):
    """The whole point of perceptual (vs. cryptographic) hashing: small
    changes shouldn't flip duplicate detection."""
    original_path = str(tmp_path / "original.png")
    _make_sharp_checkerboard(original_path)
    with Image.open(original_path) as img:
        # A very mild recompression-like change: slight blur, still visually near-identical.
        img.filter(ImageFilter.GaussianBlur(radius=0.5)).save(str(tmp_path / "recompressed.png"))

    engine = SanitizationEngine()
    result_original = engine.check(original_path)
    result_recompressed = engine.check(str(tmp_path / "recompressed.png"))

    assert engine.is_duplicate_of(result_original.perceptual_hash, result_recompressed.perceptual_hash) is True


def test_privacy_scrubber_is_invoked_before_checks(tmp_path):
    sharp_path = str(tmp_path / "sharp.png")
    _make_sharp_checkerboard(sharp_path)
    scrubbed_marker_path = str(tmp_path / "scrubbed_copy.png")
    _make_flat_gray(scrubbed_marker_path)  # deliberately different, to prove it was actually used

    class RerouteToFlatScrubber:
        def scrub(self, image_path: str) -> str:
            return scrubbed_marker_path

    engine = SanitizationEngine(
        SanitizationConfig(min_blur_score=1.0), privacy_scrubber=RerouteToFlatScrubber()
    )
    result = engine.check(sharp_path)

    # If the scrubber's return value were ignored, this would score as sharp
    # (it's the checkerboard); the flat image's low blur score proves the
    # scrubbed path was actually the one analyzed.
    assert result.is_acceptable is False
