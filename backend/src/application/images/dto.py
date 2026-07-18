"""
Imaging application-layer DTOs.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class RequestUploadUrlInput:
    owner_id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int


@dataclass(frozen=True, slots=True)
class RequestUploadUrlOutput:
    image_id: uuid.UUID
    upload_url: str
    storage_key: str
    expires_in_seconds: int


@dataclass(frozen=True, slots=True)
class ProcessImageInput:
    owner_id: uuid.UUID
    image_id: uuid.UUID
    task_type: str


@dataclass(frozen=True, slots=True)
class ProcessImageOutput:
    job_id: uuid.UUID
    status: str
    model_used: str | None
    confidence: float | None
    error_message: str | None


@dataclass(frozen=True, slots=True)
class ImageOutput:
    id: uuid.UUID
    original_filename: str
    content_type: str
    size_bytes: int
    status: str
    created_at: datetime
    latest_job_status: str | None
    latest_job_error: str | None
    latest_job_confidence: float | None


@dataclass(frozen=True, slots=True)
class DownloadUrlOutput:
    download_url: str
    expires_in_seconds: int
