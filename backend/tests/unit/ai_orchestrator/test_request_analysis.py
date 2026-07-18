"""
Unit tests for src.core.ai_orchestrator.request_analysis.
"""

import pytest

from src.core.ai_orchestrator.request_analysis import (
    analyze_image_dimensions,
    extract_payload_metadata,
)


def test_analyze_image_dimensions_computes_expected_fields():
    result = analyze_image_dimensions(1920, 1080)

    assert result.pixel_count == 1920 * 1080
    assert result.megapixels == pytest.approx(2.0736, rel=1e-3)
    assert result.aspect_ratio == pytest.approx(1920 / 1080)
    assert result.is_high_resolution is False


def test_analyze_image_dimensions_flags_high_resolution():
    result = analyze_image_dimensions(4000, 3000)  # 12 MP

    assert result.is_high_resolution is True


@pytest.mark.parametrize("width,height", [(0, 100), (100, 0), (-1, 100), (100, -1)])
def test_analyze_image_dimensions_rejects_invalid_input(width, height):
    with pytest.raises(ValueError):
        analyze_image_dimensions(width, height)


def test_extract_payload_metadata_detects_prompt():
    metadata = extract_payload_metadata({"prompt": "a sunny beach"})

    assert metadata["has_prompt"] is True
    assert metadata["prompt_length"] == len("a sunny beach")


def test_extract_payload_metadata_detects_point_coords():
    metadata = extract_payload_metadata({"point_coords": [[1, 2], [3, 4]]})

    assert metadata["point_count"] == 2


def test_extract_payload_metadata_returns_empty_for_unrecognized_payload():
    assert extract_payload_metadata({"image_uri": "x"}) == {}
