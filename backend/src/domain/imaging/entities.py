"""
Imaging domain entities.
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from src.domain.imaging.value_objects import ImageStatus, JobStatus


@dataclass(slots=True)
class Image:
    """An uploaded (or upload-pending) image and its lifecycle state.

    Attributes:
        id: Unique identifier.
        owner_id: The user who uploaded this image.
        original_filename: Client-supplied filename, for display only --
            never used to construct a storage path (see `storage_key`).
        content_type: Validated MIME type (see `value_objects.validate_content_type`).
        size_bytes: Validated file size (see `value_objects.validate_size`).
        storage_key: Object storage key for the original upload. Generated
            server-side (UUID-based), never derived from user input, to
            avoid path traversal or collision issues.
        status: Current lifecycle stage.
        created_at: Upload record creation timestamp (UTC).
    """

    owner_id: uuid.UUID
    original_filename: str
    content_type: str
    size_bytes: int
    storage_key: str
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    status: ImageStatus = ImageStatus.PENDING_UPLOAD
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def mark_uploaded(self) -> None:
        """Transitions the image to UPLOADED after a confirmed successful upload."""
        self.status = ImageStatus.UPLOADED

    def mark_processing(self) -> None:
        """Transitions the image to PROCESSING when a job starts."""
        self.status = ImageStatus.PROCESSING

    def mark_completed(self) -> None:
        """Transitions the image to COMPLETED when its job succeeds."""
        self.status = ImageStatus.COMPLETED

    def mark_failed(self) -> None:
        """Transitions the image to FAILED when its job fails."""
        self.status = ImageStatus.FAILED


@dataclass(slots=True)
class ProcessingJob:
    """A single AI-processing operation run against an image.

    Attributes:
        id: Unique identifier.
        image_id: The image this job processes.
        task_type: Which AI task this job requested (see
            `core.ai_orchestrator.abstractions.TaskType`), stored as a
            plain string here so the imaging domain doesn't import the AI
            orchestrator's types directly -- Clean Architecture's bounded
            contexts stay decoupled; the API layer translates between them.
        status: Current lifecycle stage.
        model_used: Registry key of whichever model actually served this
            job (recorded after the fact -- useful for auditing which
            model produced a given result once champions change over time).
        confidence: The serving model's self-reported confidence for this result.
        result_storage_key: Object storage key for the result, once succeeded.
        error_message: Populated if the job failed.
        created_at: Job creation timestamp (UTC).
        completed_at: Job completion timestamp (UTC), whether succeeded or failed.
    """

    image_id: uuid.UUID
    task_type: str
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    status: JobStatus = JobStatus.PENDING
    model_used: str | None = None
    confidence: float | None = None
    result_storage_key: str | None = None
    error_message: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: datetime | None = None

    def mark_succeeded(self, *, model_used: str, confidence: float, result_storage_key: str) -> None:
        """Records a successful processing result.

        Args:
            model_used: Registry key of the model that produced this result.
            confidence: The model's self-reported confidence.
            result_storage_key: Object storage key where the result was saved.
        """
        self.status = JobStatus.SUCCEEDED
        self.model_used = model_used
        self.confidence = confidence
        self.result_storage_key = result_storage_key
        self.completed_at = datetime.now(timezone.utc)

    def mark_failed(self, *, error_message: str) -> None:
        """Records a failed processing attempt.

        Args:
            error_message: A user-safe description of what went wrong.
        """
        self.status = JobStatus.FAILED
        self.error_message = error_message
        self.completed_at = datetime.now(timezone.utc)
