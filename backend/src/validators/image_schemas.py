"""
Pydantic schemas for the Image Editing API.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class RequestUploadUrlRequest(BaseModel):
    """Request body for POST /images/upload-url."""

    filename: str = Field(min_length=1, max_length=512)
    content_type: str
    size_bytes: int = Field(gt=0)


class RequestUploadUrlResponse(BaseModel):
    """Response body for POST /images/upload-url."""

    image_id: uuid.UUID
    upload_url: str
    storage_key: str
    expires_in_seconds: int


class ProcessImageRequest(BaseModel):
    """Request body for POST /images/{image_id}/process."""

    task_type: str = Field(
        description="One of the AI Orchestrator's registered task types, e.g. 'background_removal'."
    )


class ProcessImageResponse(BaseModel):
    """Response body for POST /images/{image_id}/process."""

    job_id: uuid.UUID
    status: str
    model_used: str | None
    confidence: float | None
    error_message: str | None


class ImageResponse(BaseModel):
    """Response body describing a single image and its latest job status."""

    id: uuid.UUID
    original_filename: str
    content_type: str
    size_bytes: int
    status: str
    created_at: datetime
    latest_job_status: str | None
    latest_job_error: str | None
    latest_job_confidence: float | None


class DownloadUrlResponse(BaseModel):
    """Response body for GET /images/{image_id}/download-url."""

    download_url: str
    expires_in_seconds: int
