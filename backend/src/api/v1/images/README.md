# Image Editing Core (`images`)

## Module Purpose

Owns the upload -> process -> download lifecycle for a single image: this
is where every other bounded context's work becomes visible to a user. It
is the first bounded context to call the AI Orchestrator's
`InferenceRouter.route()` as part of a real feature, not a diagnostic.

## Responsibilities

- Issue presigned upload URLs and track image records through their lifecycle.
- Confirm uploads actually landed in object storage (never trust the client's say-so).
- Run AI tasks against uploaded images via the AI Orchestrator, recording
  which model served each result and at what confidence.
- Provide processing history and presigned download URLs for original and processed variants.

**Explicitly not this module's responsibility:** asynchronous/queued
processing with progress streaming (Phase 4, Batch Processing) -- Phase 3 is
deliberately synchronous, request/response. Actually writing processed
image bytes to object storage (Phase 7, alongside real adapter execution --
see Internal Workflow below). Multi-image batch uploads (also Phase 4).

## Internal Architecture

Same Clean Architecture layering as Identity & Access:

```
domain/imaging/            Image, ProcessingJob entities; ImageStatus, JobStatus; repository interfaces; exceptions
application/images/        One use case per operation (upload URL, confirm, process, get, list, download URL)
infrastructure/storage/    ObjectStorageClient interface + S3ObjectStorageClient (boto3)
infrastructure/db/repositories/  SQLAlchemy implementations
models/imaging.py          ImageModel, ProcessingJobModel
validators/image_schemas.py Pydantic schemas
api/v1/images/              FastAPI router + dependencies
```

The one new dependency direction worth naming explicitly:
`application/images/process_image.py` imports
`core.ai_orchestrator.router.InferenceRouter` directly -- this is the first
cross-bounded-context dependency in the codebase. It's intentional and
one-directional (imaging depends on the AI orchestrator, never the
reverse); `domain/imaging` itself still imports nothing from the AI
orchestrator, keeping the *domain* layer decoupled even though the
*application* layer for this one use case is not.

## Dependencies

- `boto3` -- object storage (S3/MinIO).
- `core.ai_orchestrator` -- for `ProcessImageUseCase` only.
- Standard cross-cutting modules (`config`, `exceptions`, `logging`, `utilities`).

## Configuration

Reuses the object storage settings from `.env.example`
(`OBJECT_STORAGE_*`) already established in Phase 1. No new environment
variables -- this module doesn't hardcode anything model- or
storage-location-specific; those all flow through existing config.

## Public APIs

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/images/upload-url` | Create a pending image record, get a presigned upload URL |
| POST | `/api/v1/images/{id}/confirm-upload` | Confirm the file landed in storage |
| POST | `/api/v1/images/{id}/process` | Run an AI task, synchronously |
| GET | `/api/v1/images` | Paginated list of the caller's images |
| GET | `/api/v1/images/{id}` | Single image + latest job status |
| GET | `/api/v1/images/{id}/download-url` | Presigned download URL (`?variant=original\|processed`) |

Full schemas at `/docs`. All endpoints require authentication
(`get_current_user`) and enforce per-user ownership -- one user can never
read or process another's images, checked in every use case, not just at
the API boundary.

### Error codes this module can return

| Code | HTTP status | Meaning |
|---|---|---|
| `UNSUPPORTED_CONTENT_TYPE` | 422 | Upload isn't JPEG/PNG/WebP |
| `FILE_TOO_LARGE` | 422 | Upload exceeds the 25MB limit (or non-positive size) |
| `IMAGE_NOT_FOUND` | 404 | No such image |
| `IMAGE_NOT_OWNED` | 403 | Image belongs to a different user |
| `IMAGE_NOT_UPLOADED` | 422 | Processing requested before upload was confirmed |
| `RESULT_NOT_AVAILABLE` | 422 | Requested the processed variant before any job succeeded |

## Internal Workflow

1. **Upload**: client requests a presigned URL -> uploads directly to
   object storage (bytes never touch the API server) -> client calls
   confirm-upload -> server verifies via `object_exists` before flipping status.
2. **Process**: validates the image is uploaded -> creates a `ProcessingJob`
   -> builds an `InferenceRequest` with a presigned *download* URL for the
   original (so the eventual real adapter can fetch the image without the
   API server ever holding the bytes either) -> calls
   `InferenceRouter.route()` -> records the result (or failure) on both the
   job and the image.
3. **Download**: presigned URL for either the original or, once a job has
   succeeded, the processed result.

**What "process" does today vs. Phase 7**: the full job/image state
machine, ownership checks, and API contract are real and final. What's
still a placeholder is the actual byte-level write of `result.output` to
the `results/` storage key -- that depends on each adapter's concrete
output format (a mask tensor from RMBG-2.0 vs. a generated image from
SDXL look nothing alike), and is deferred to Phase 7 alongside real adapter
execution, per the AI Orchestrator module README's "What's Real vs. What's
a Contract" table. Today, a real GPU deployment would successfully call
the adapter and get a real `PredictionResult`, but the result storage key
returned to the client won't yet have real bytes behind it.

## Security Considerations

- **Ownership is checked in the use case, not just route-level auth.**
  `get_current_user` proves *who* is calling; every use case additionally
  checks `image.owner_id == owner_id` before returning or mutating
  anything -- a missing per-object check is one of the most common real
  authorization bugs, so it's enforced at the layer that actually has the
  object, not assumed from the route.
- **Upload confirmation is server-verified.** `ConfirmUploadUseCase` calls
  `object_exists` rather than trusting a client's "yes I uploaded it" --
  otherwise a client could mark an image "uploaded" that was never
  actually written, and `ProcessImageUseCase` would fail confusingly later
  instead of rejecting clearly now.
- **Storage keys are server-generated UUIDs**, never derived from the
  client-supplied filename -- avoids path traversal and key collisions.
- **A failed AI operation is not a transport error.** `process_image`
  returns 200 with a `status: "failed"` body rather than a 5xx, since the
  *request* succeeded (processing was correctly attempted); this
  distinction matters for client retry logic -- retrying a 200 "failed job"
  response is a product decision (show the user an error, maybe offer
  retry), not a network-level retry.

## Performance Considerations

- Phase 3's processing is synchronous -- a slow or hung inference call
  blocks that request/worker until the circuit breaker's own logic (or a
  future request timeout) resolves it. This is an accepted, temporary
  trade-off for a single-image feature; Batch Processing (Phase 4) is the
  point at which this needs to become queue-based regardless of single-image latency.
- `list_for_owner`/pagination uses `LIMIT`/`OFFSET`, fine at Phase 3's
  scale; revisit with keyset pagination if any user's image count grows
  large enough for `OFFSET` to become a real cost.

## Common Errors & Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `422 IMAGE_NOT_UPLOADED` right after a successful-looking upload | Client called `/process` before calling `/confirm-upload`, or the confirm call itself failed silently | Always await confirm-upload's response before calling process |
| `/process` always returns `status: "failed"` with `model_used: null` | No circuit breaker registered for the requested task, and the champion adapter has no real weights in this environment | Expected in this sandbox (see AI Orchestrator README); register a circuit breaker with a working fallback for any task reaching real users |
| `/process` succeeds but `confidence: 0.0` | The circuit breaker fell back to `PassthroughFallbackAdapter` -- the primary model is down or genuinely low-confidence | Check the primary model's health; this is the resilience pattern working as designed, not a bug |

## Maintenance Guide

- Adding a new processable task: register the task's model(s) in
  `config/ai_models.yaml`, wire a circuit breaker for it in
  `core/ai_orchestrator/bootstrap.py` (following the
  `_wire_background_removal_circuit_breaker` pattern), and it's callable
  via the existing `/process` endpoint with no code change to this module
  -- `task_type` is just a string routed through to `TaskType(...)`.
- If adding a task-specific request payload beyond `{"image_uri": ...}`
  (e.g. SDXL's `prompt`), extend `ProcessImageRequest` and
  `ProcessImageInput` to carry it through; keep the AI Orchestrator's
  `InferenceRequest.payload` as the single place task-specific fields converge.

## Future Extension Points

- **Phase 4** builds `batch` on top of this module's `ProcessImageUseCase`
  -- expect that use case to be reused (called per-item from a queue
  consumer) rather than duplicated.
- **Phase 7** adds the real byte-level result-writing step noted above,
  and per-task result post-processing (e.g. compositing a generated
  background) that varies by `TaskType`.
- **Soft-delete / retention policy** for images and their storage
  objects -- not scoped yet; currently images persist indefinitely once uploaded.
