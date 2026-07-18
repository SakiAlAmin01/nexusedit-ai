"""
Imaging domain value objects.
"""

from enum import Enum

_ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
_MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB, per the PRD's upload limit


class ImageStatus(str, Enum):
    """Lifecycle of an uploaded image."""

    PENDING_UPLOAD = "pending_upload"  # presigned URL issued, upload not yet confirmed
    UPLOADED = "uploaded"  # confirmed present in object storage, not yet processed
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class JobStatus(str, Enum):
    """Lifecycle of a single processing job."""

    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


def validate_content_type(content_type: str) -> None:
    """Validates that an upload's declared MIME type is supported.

    Args:
        content_type: The client-declared MIME type.

    Raises:
        ValueError: If the content type isn't one of the supported image formats.
    """
    if content_type not in _ALLOWED_CONTENT_TYPES:
        raise ValueError(
            f"Unsupported content type '{content_type}'. Supported: {sorted(_ALLOWED_CONTENT_TYPES)}"
        )


def validate_size(size_bytes: int) -> None:
    """Validates that an upload's declared size is within the platform limit.

    Args:
        size_bytes: The client-declared file size in bytes.

    Raises:
        ValueError: If the size is non-positive or exceeds the maximum.
    """
    if size_bytes <= 0:
        raise ValueError("File size must be positive.")
    if size_bytes > _MAX_UPLOAD_BYTES:
        raise ValueError(f"File size {size_bytes} exceeds the {_MAX_UPLOAD_BYTES}-byte limit.")
