# Changelog

All notable changes to this project are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versioning follows
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.5.0] — Multi-Model Orchestration Engine, Dataset Lifecycle, and Upload/Editor UI

Implements Prompt 06 Parts 2 and 3 against the AI Orchestrator foundation
from v0.3.0, plus the frontend upload/editor UI flagged as outstanding
since Phase 3.

### Added — Multi-Model Orchestration (Prompt 06 Part 2)
- `request_analysis.py`: real image-dimension/complexity analysis (PIL-based, executable).
- `decision_engine.py`: `DecisionEngine` + `PolicyRegistry` — policy-driven model selection weighing historical success rate, latency, cost, and GPU congestion; every decision logged with rationale.
- `dag_pipeline.py`: `DAGPipeline` — real multi-step workflows (detect → segment → restore) with actual context passing between steps, distinct from `CascadePipeline`'s "same task, try again" semantics.
- `confidence_fallback.py`: `ConfidenceFallbackController` — immediate per-request fallback on a single low-confidence result, complementing (not replacing) `CircuitBreaker`'s streak-based systemic protection.
- `warm_pool.py`: `ModelResidencyManager` — real hot/cold usage-frequency tracking for warm-up decisions.
- `ResourceExhaustionError`: CUDA-OOM-specific exception subclass, auto-detected in `base_adapter.py`.
- `InferenceRouter.route_with_policy()`: wires the Decision Engine into real routing, feeding outcomes back into its stats.
- `config/policy_registry.yaml`: per-task default routing preference + per-model cost weights.
- 40+ new unit tests, all additionally verified by live execution against real Python.

### Added — Dataset Lifecycle (Prompt 06 Part 3)
- `dataset/sanitization.py`: `SanitizationEngine` — **real, executed** blur detection (Laplacian variance) and perceptual hashing (average-hash) against generated test images; a `PrivacyScrubber` interface with an honest no-op default.
- `dataset/active_learning.py`: `ActiveLearningSelector` — confidence-based Gold/Silver/human-review routing and review-queue ranking.
- `dataset/catalog.py`: `DatasetCatalog` — Bronze/Silver/Gold tiers with origin, annotation-method, and usage-frequency tracking.
- `dataset/annotation_service.py`: `AnnotationService` — teacher-student auto-labeling using any registered `AIModel` as a swappable teacher.
- `dataset/version_manager.py`: `ContentHashVersioner` (real, dependency-free default) + `DVCVersioner` (real DVC-CLI integration, alternative Strategy).
- `infrastructure/storage/local_client.py`: `LocalObjectStorageClient` — completes the Local/S3/GCS storage abstraction swap.
- 25+ new unit tests, including the sanitization engine's algorithms run against real generated images in this sandbox.

### Added — Frontend Upload/Editor UI
- `app/api-client.ts`: auth-token attachment + automatic 401 silent-refresh retry (fulfilling a TODO left since Phase 2).
- `services/image-service.ts`: end-to-end upload (presigned URL → direct S3 PUT → confirm), process, list, get, download-url.
- `features/editor/`: `UploadDropzone` (drag-and-drop + click), `ImageCard` (status, task selection, run action), `TaskSelector`.
- `app/(dashboard)/editor`: gallery + upload page; `app/(dashboard)/editor/[imageId]`: detail page with preview and downloads.
- Dashboard nav and landing page now link to the editor.

### Fixed
- Caught during this pass's own review: `/editor` is a top-level URL (route groups don't add path segments), so `middleware.ts`'s matcher didn't actually protect it. Fixed before shipping.

## [0.4.0] — Phase 3: Image Editing Core

### Added
- `images` bounded context: `Image`/`ProcessingJob` domain entities, `ImageStatus`/`JobStatus` lifecycles, repository interfaces + SQLAlchemy implementations, migration `0002`.
- `ObjectStorageClient` abstraction + `S3ObjectStorageClient` (boto3, works against both AWS S3 and MinIO).
- Use cases: request upload URL, confirm upload, process image (first real caller of `InferenceRouter.route()`), get/list/download-url.
- API: `POST /images/upload-url`, `POST /images/{id}/confirm-upload`, `POST /images/{id}/process`, `GET /images`, `GET /images/{id}`, `GET /images/{id}/download-url`.
- `PassthroughFallbackAdapter`: an honest degraded-mode circuit-breaker fallback for tasks with only one registered foundation model.
- Circuit breaker wired for `background_removal` in `core/ai_orchestrator/bootstrap.py` — the first task-reaching-real-users to get one, per the AI Orchestrator's own Security Considerations.
- 30+ new unit tests (including a test exercising the *real* `InferenceRouter` + `CircuitBreaker` with only the AI model faked) and 5 new integration tests against real SQL.
- The full upload → confirm → process → get → list → download flow was verified by live execution in the sandbox, not just unit tests.

## [0.3.0] — AI Orchestrator Foundation (Prompt 06) + Frontend Auth UI

Built out of sequence, ahead of Phase 3, at the user's explicit request.

### Added
- AI Orchestrator (`backend/src/core/ai_orchestrator/`): `AIModel`/`Pipeline`/`Evaluator` abstractions, `ModelRegistry` with env-var-driven config loading, `InferenceRouter` with cascading pipeline support, `CircuitBreaker` with automatic fallback, `ChampionChallengerComparator`/`AutoPromotionService` for statistically-gated automatic model promotion, `DatasetQualityGate`, `TrainingOrchestrator` + `Trainer` protocol, pure retraining-schedule decision logic.
- 9 foundation-model adapters: RMBG-2.0, SAM 2, Grounding DINO, Real-ESRGAN, GFPGAN, CodeFormer, LaMa, SDXL, ControlNet — plus a generic custom-model adapter for proprietary TorchScript checkpoints.
- AI diagnostics API: `GET /api/v1/ai/models`, `GET /api/v1/ai/route`, `POST /api/v1/ai/promote`.
- 40 unit tests for the orchestration logic (registry, router/cascading, circuit breaker, promotion, quality gate, training orchestrator), plus live runtime verification in the sandbox using fake models.
- Frontend login/register UI: `LoginForm` (with integrated MFA challenge step), `RegisterForm`, Zod schemas mirroring backend validation.
- BFF auth pattern: `app/api/auth/*` Route Handlers set/read the refresh token as an httpOnly cookie; the access token lives only in memory client-side (Zustand, non-persisted).
- `middleware.ts` route protection for `/dashboard` and `/admin`.
- Minimal authenticated `/dashboard` landing page proving the full auth loop (silent refresh, profile fetch, logout) end to end.

### Security
- Foundation model licenses (RMBG-2.0, CodeFormer) recorded in the registry as requiring verification before commercial production use — see `core/ai_orchestrator/README.md`.

### Fixed
- Caught during this pass's own review (before shipping, not after): the AI diagnostics API's `/models` endpoint could read an empty, never-YAML-loaded registry depending on call order. Fixed via a single guaranteed-loaded `get_ai_registry()` entry point, re-verified by execution.

## [0.2.0] — Phase 2: Identity & Access

### Added
- User registration, login, logout endpoints (`/api/v1/auth/*`).
- JWT access/refresh token issuance and verification, with refresh token
  rotation and server-side revocation.
- TOTP-based multi-factor authentication (enrollment + confirmation).
- Role-based access control (`user`, `org_admin`, `admin`, `super_admin`)
  with a `require_role` route dependency.
- `users` and `refresh_tokens` tables (Alembic migration `0001`).
- Unit tests for identity domain, application, and infrastructure layers;
  integration tests for identity repositories against SQLite.
- Prometheus metrics endpoint (`/metrics`) via `prometheus-fastapi-instrumentator`.
- Optional local observability stack (Prometheus, Grafana, Loki, Promtail) under `monitoring/`.
- Coverage gate (80%) enforced in CI.
- Project documentation: `docs/ARCHITECTURE.md`, `CONTRIBUTING.md`, `TESTING.md`, `BACKUP_RECOVERY.md`, module README for the auth bounded context.
- Locust benchmark script for the currently-implemented API surface.

### Security
- Passwords hashed with bcrypt; MFA secrets currently stored in plaintext
  pending Phase 9 encryption-at-rest hardening (documented in
  `backend/src/api/v1/auth/README.md`'s Security Considerations).

## [0.1.0] — Phase 1: Project Foundation & Scaffolding

### Added
- Monorepo structure matching the System Architecture Blueprint (backend
  Clean Architecture layers, frontend feature-module layout).
- FastAPI application skeleton: config, structured JSON logging, global
  exception handling, correlation ID middleware.
- Async SQLAlchemy + Redis connection infrastructure.
- Health/readiness endpoints (`/api/v1/health/live`, `/api/v1/health/ready`).
- GPU worker pool entrypoint (dependency verification + graceful shutdown; no inference yet).
- Next.js 15 frontend with the design system tokens from the UI/UX Blueprint, dark-mode-default theming, and a landing page wired to the live health check.
- Docker Compose local dev stack (Postgres, Redis, MinIO, backend, worker, frontend).
- CI/CD: backend lint/test/build, frontend lint/typecheck/build, dependency + secret scanning.
