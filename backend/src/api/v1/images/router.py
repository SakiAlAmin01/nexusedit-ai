"""
Images API router.
"""

import uuid

from fastapi import APIRouter, Depends, Query, status

from src.api.v1.auth.dependencies import get_current_user
from src.api.v1.images.dependencies import (
    get_ai_router,
    get_image_repository,
    get_processing_job_repository,
    get_storage_client,
)
from src.application.images.confirm_upload import ConfirmUploadUseCase
from src.application.images.dto import ProcessImageInput, RequestUploadUrlInput
from src.application.images.get_image import GetDownloadUrlUseCase, GetImageUseCase, ListImagesUseCase
from src.application.images.process_image import ProcessImageUseCase
from src.application.images.request_upload_url import RequestUploadUrlUseCase
from src.core.ai_orchestrator.router import InferenceRouter
from src.domain.identity.entities import User
from src.infrastructure.db.repositories.image_repository import SqlAlchemyImageRepository
from src.infrastructure.db.repositories.processing_job_repository import (
    SqlAlchemyProcessingJobRepository,
)
from src.infrastructure.storage.object_storage import ObjectStorageClient
from src.utilities.response_envelope import success_envelope
from src.validators.image_schemas import (
    DownloadUrlResponse,
    ImageResponse,
    ProcessImageRequest,
    ProcessImageResponse,
    RequestUploadUrlRequest,
    RequestUploadUrlResponse,
)

router = APIRouter(prefix="/images", tags=["Image Editing"])


@router.post(
    "/upload-url",
    response_model=RequestUploadUrlResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an image record and get a presigned upload URL",
    responses={422: {"description": "Unsupported content type or file too large."}},
)
async def request_upload_url(
    body: RequestUploadUrlRequest,
    current_user: User = Depends(get_current_user),
    image_repository: SqlAlchemyImageRepository = Depends(get_image_repository),
    storage_client: ObjectStorageClient = Depends(get_storage_client),
) -> dict:
    """Issues a presigned URL the client uploads directly to object storage.

    The file never passes through this API server. Call
    `POST /images/{image_id}/confirm-upload` once the upload completes.
    """
    use_case = RequestUploadUrlUseCase(image_repository, storage_client)
    result = await use_case.execute(
        RequestUploadUrlInput(
            owner_id=current_user.id,
            filename=body.filename,
            content_type=body.content_type,
            size_bytes=body.size_bytes,
        )
    )
    return success_envelope(RequestUploadUrlResponse(**result.__dict__).model_dump())


@router.post(
    "/{image_id}/confirm-upload",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Confirm an upload completed successfully",
    responses={422: {"description": "No object found yet at the image's storage location."}},
)
async def confirm_upload(
    image_id: str,
    current_user: User = Depends(get_current_user),
    image_repository: SqlAlchemyImageRepository = Depends(get_image_repository),
    storage_client: ObjectStorageClient = Depends(get_storage_client),
) -> None:
    """Verifies the file actually landed in object storage before marking it uploaded."""
    use_case = ConfirmUploadUseCase(image_repository, storage_client)
    await use_case.execute(current_user.id, uuid.UUID(image_id))


@router.post(
    "/{image_id}/process",
    response_model=ProcessImageResponse,
    summary="Run an AI task against an uploaded image",
    responses={
        422: {"description": "Image not yet uploaded, or unrecognized task_type."},
    },
)
async def process_image(
    image_id: str,
    body: ProcessImageRequest,
    current_user: User = Depends(get_current_user),
    image_repository: SqlAlchemyImageRepository = Depends(get_image_repository),
    job_repository: SqlAlchemyProcessingJobRepository = Depends(get_processing_job_repository),
    storage_client: ObjectStorageClient = Depends(get_storage_client),
    inference_router: InferenceRouter = Depends(get_ai_router),
) -> dict:
    """Runs the requested AI task synchronously and returns the outcome.

    A failed AI operation (e.g. every registered model for this task is
    circuit-broken) returns 200 with a failed-status job body, not an
    error status -- the API request itself succeeded; the processing
    attempt's own outcome is data, not a transport error.
    """
    use_case = ProcessImageUseCase(image_repository, job_repository, storage_client, inference_router)
    result = await use_case.execute(
        ProcessImageInput(owner_id=current_user.id, image_id=uuid.UUID(image_id), task_type=body.task_type)
    )
    return success_envelope(ProcessImageResponse(**result.__dict__).model_dump())


@router.get(
    "",
    response_model=list[ImageResponse],
    summary="List the caller's uploaded images",
)
async def list_images(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    image_repository: SqlAlchemyImageRepository = Depends(get_image_repository),
    job_repository: SqlAlchemyProcessingJobRepository = Depends(get_processing_job_repository),
) -> dict:
    """Returns a paginated page of the caller's images, most recent first."""
    use_case = ListImagesUseCase(image_repository, job_repository)
    results = await use_case.execute(current_user.id, limit=limit, offset=offset)
    return success_envelope([ImageResponse(**r.__dict__).model_dump() for r in results])


@router.get(
    "/{image_id}",
    response_model=ImageResponse,
    summary="Get a single image and its latest processing status",
)
async def get_image(
    image_id: str,
    current_user: User = Depends(get_current_user),
    image_repository: SqlAlchemyImageRepository = Depends(get_image_repository),
    job_repository: SqlAlchemyProcessingJobRepository = Depends(get_processing_job_repository),
) -> dict:
    """Returns the image's metadata plus its most recent job's status."""
    use_case = GetImageUseCase(image_repository, job_repository)
    result = await use_case.execute(current_user.id, uuid.UUID(image_id))
    return success_envelope(ImageResponse(**result.__dict__).model_dump())


@router.get(
    "/{image_id}/download-url",
    response_model=DownloadUrlResponse,
    summary="Get a presigned download URL for the original or processed image",
    responses={422: {"description": "Requested the processed variant, but no job has succeeded yet."}},
)
async def get_download_url(
    image_id: str,
    variant: str = Query(default="original", pattern="^(original|processed)$"),
    current_user: User = Depends(get_current_user),
    image_repository: SqlAlchemyImageRepository = Depends(get_image_repository),
    job_repository: SqlAlchemyProcessingJobRepository = Depends(get_processing_job_repository),
    storage_client: ObjectStorageClient = Depends(get_storage_client),
) -> dict:
    """Returns a short-lived presigned URL for downloading the requested variant."""
    use_case = GetDownloadUrlUseCase(image_repository, job_repository, storage_client)
    result = await use_case.execute(current_user.id, uuid.UUID(image_id), variant=variant)
    return success_envelope(DownloadUrlResponse(**result.__dict__).model_dump())
