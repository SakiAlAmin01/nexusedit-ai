"""
Unit tests for src.domain.imaging.value_objects.
"""

import pytest

from src.domain.imaging.value_objects import validate_content_type, validate_size


@pytest.mark.parametrize("content_type", ["image/jpeg", "image/png", "image/webp"])
def test_validate_content_type_accepts_supported_types(content_type):
    validate_content_type(content_type)  # should not raise


@pytest.mark.parametrize("content_type", ["application/pdf", "image/gif", "text/plain", ""])
def test_validate_content_type_rejects_unsupported_types(content_type):
    with pytest.raises(ValueError):
        validate_content_type(content_type)


def test_validate_size_accepts_reasonable_size():
    validate_size(5 * 1024 * 1024)  # should not raise


def test_validate_size_rejects_zero():
    with pytest.raises(ValueError):
        validate_size(0)


def test_validate_size_rejects_negative():
    with pytest.raises(ValueError):
        validate_size(-1)


def test_validate_size_rejects_oversized():
    with pytest.raises(ValueError):
        validate_size(100 * 1024 * 1024)
