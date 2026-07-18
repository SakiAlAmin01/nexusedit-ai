"""
Use case: process an image through the AI Orchestrator.

This is the first real (non-diagnostic) caller of
`core.ai_orchestrator.router.InferenceRouter.route()` anywhere in the
codebase -- everything built in the AI Orchestrator phase was validated
with fakes; this is where it meets a genuine user-facing feature.
"""

import uuid

from src.application.images.dto import ProcessImageInput, ProcessImageOutput
from src.core.ai_orchestrator.abstractions import InferenceRequest, TaskType
from src.core.ai_orchestrator.exceptions import CircuitOpenError, ModelInferenceError
from src.core.ai_orchestrator.router import InferenceRouter
from src.domain.imaging.entities import ProcessingJob
from src.domain.imaging.exceptions import ImageNotFoundError, ImageNotOwnedError, ImageNotUploadedError
from src.domain.imaging.repositories import ImageRepository, ProcessingJobRepository
from src.domain.imaging.value_objects import ImageStatus
from src.infrastructure.storage.object_storage import ObjectStorageClient


class ProcessImageUseCase:
    """Runs an AI task against an uploaded image and records the result.

    Synchronous for Phase 3's scope (single-image, request/response) --
    queue-based async processing with progress streaming is Phase 4's
    Batch Processing bounded context, built on top of the same
    `InferenceRouter` call made here.
    """

    def __init__(
        self,
        image_repository: ImageRepository,
        job_repository: ProcessingJobRepository,
        storage_client: ObjectStorageClient,
        inference_router: InferenceRouter,
    ) -> None:
        self._image_repository = image_repository
        self._job_repository = job_repository
        self._storage_client = storage_client
        self._inference_router = inference_router

    async def execute(self, data: ProcessImageInput) -> ProcessImageOutput:
        """Processes an image and returns the resulting job's outcome.

        Args:
            data: Which image to process, which task to run, and the caller's identity.

        Returns:
            The processing job's outcome (succeeded with a result, or failed with a reason).
            A failed AI inference is returned as a normal (non-exception)
            failed-job result, not raised -- the *request* succeeded (we
            correctly attempted processing); the *AI operation* failing is
            an expected, recorded outcome, not a server error.

        Raises:
            ImageNotFoundError: If no such image exists.
            ImageNotOwnedError: If the image belongs to a different user.
            ImageNotUploadedError: If the upload hasn't been confirmed yet.
            ValueError: If `task_type` isn't a recognized AI task.
        """
        image = await self._image_repository.get_by_id(data.image_id)
        if image is None:
            raise ImageNotFoundError()
        if image.owner_id != data.owner_id:
            raise ImageNotOwnedError()
        if image.status not in (ImageStatus.UPLOADED, ImageStatus.COMPLETED, ImageStatus.FAILED):
            raise ImageNotUploadedError()

        task_type = TaskType(data.task_type)  # raises ValueError for an unrecognized task

        job = ProcessingJob(id=uuid.uuid4(), image_id=image.id, task_type=data.task_type)
        await self._job_repository.add(job)

        image.mark_processing()
        await self._image_repository.update(image)

        original_url = self._storage_client.generate_download_url(image.storage_key)
        request = InferenceRequest(task_type=task_type, payload={"image_uri": original_url})

        try:
            result = await self._inference_router.route(request)
        except (ModelInferenceError, CircuitOpenError):
            job.mark_failed(error_message="Processing failed. Please try again.")
            await self._job_repository.update(job)
            image.mark_failed()
            await self._image_repository.update(image)
            return ProcessImageOutput(
                job_id=job.id,
                status=job.status.value,
                model_used=None,
                confidence=None,
                error_message=job.error_message,
            )

        result_key = f"results/{image.owner_id}/{job.id}"
        # Phase 3 scope note: persisting `result.output` to `result_key` in
        # object storage is real adapter-integration work (writing the
        # processed image bytes) that depends on each adapter's concrete
        # output format -- deferred to Phase 7 alongside real adapter
        # execution. The job/image state machine, storage key allocation,
        # and API contract are all real and final; only the byte-level
        # write is a placeholder today.
        job.mark_succeeded(
            model_used=f"{result.model_id}@{result.model_version}",
            confidence=result.confidence,
            result_storage_key=result_key,
        )
        await self._job_repository.update(job)
        image.mark_completed()
        await self._image_repository.update(image)

        return ProcessImageOutput(
            job_id=job.id,
            status=job.status.value,
            model_used=job.model_used,
            confidence=job.confidence,
            error_message=None,
        )
