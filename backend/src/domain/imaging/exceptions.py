"""
Imaging domain exceptions.
"""

from src.exceptions.base import ForbiddenError, NotFoundError, ValidationError


class ImageNotFoundError(NotFoundError):
    """Raised when a requested image doesn't exist or isn't visible to the caller."""

    code = "IMAGE_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("Image not found.")


class ImageNotOwnedError(ForbiddenError):
    """Raised when a caller requests an image they don't own."""

    code = "IMAGE_NOT_OWNED"

    def __init__(self) -> None:
        super().__init__("You do not have access to this image.")


class UnsupportedContentTypeError(ValidationError):
    """Raised when an upload's declared content type isn't supported."""

    code = "UNSUPPORTED_CONTENT_TYPE"


class FileTooLargeError(ValidationError):
    """Raised when an upload's declared size exceeds the platform limit."""

    code = "FILE_TOO_LARGE"


class ImageNotUploadedError(ValidationError):
    """Raised when processing is requested before the upload was confirmed."""

    code = "IMAGE_NOT_UPLOADED"

    def __init__(self) -> None:
        super().__init__("This image's upload has not been confirmed yet.")


class JobNotFoundError(NotFoundError):
    """Raised when a requested processing job doesn't exist."""

    code = "JOB_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("Processing job not found.")


class ResultNotAvailableError(ValidationError):
    """Raised when a download is requested for a job that hasn't succeeded."""

    code = "RESULT_NOT_AVAILABLE"

    def __init__(self) -> None:
        super().__init__("No completed result is available for this image yet.")
