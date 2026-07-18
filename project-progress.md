# Project Progress — NexusEdit AI

> This file is the project's permanent memory and single source of truth
> for development status. It is updated at the end of every phase, and any
> time a mid-phase audit changes something. Do not infer project state from
> conversation history — infer it from this file.

## Project Overview

An enterprise-grade AI background-removal and image-editing platform
(a Remove.bg-class product), built against four source-of-truth blueprints:
PRD, System Architecture, AI/ML Architecture, and UI/UX Design (see root
`README.md` for links). Backend: FastAPI modular monolith + separate GPU
worker pool. Frontend: Next.js 15 App Router.

- **Current Version:** 0.5.0
- **Current Development Phase:** Phase 3 complete; Multi-Model Orchestration Engine + Dataset Lifecycle (Prompt 06 Parts 2 & 3) and the upload/editor UI built out of sequence at the user's request. Phase 4 (Batch Processing) not started
- **Last Updated:** 2026-07-11
- **Last Updated By:** Multi-Model Orchestration Engine, Dataset Lifecycle, and frontend upload/editor UI implementation

## Completed Modules

- ✅ Project scaffolding (monorepo structure, config, logging, error handling)
- ✅ Health/readiness endpoints
- ✅ CI/CD (lint, type-check, test, coverage gate, migration round-trip check, Docker build validation, dependency + secret scanning)
- ✅ Docker Compose local dev stack (Postgres, Redis, MinIO, backend, worker, frontend)
- ✅ Observability stack (Prometheus, Grafana, Loki, Promtail) + alert threshold documentation
- ✅ Frontend design system (tokens, theming) + landing page
- ✅ Identity & Access backend: registration, login, JWT access/refresh with rotation, logout (single + all-devices), TOTP MFA enrollment/confirmation, RBAC
- ✅ Identity & Access frontend: login/register forms with MFA challenge step, BFF pattern (httpOnly refresh cookie, in-memory access token), silent session restore, route-protection middleware
- ✅ AI Orchestrator foundation (Prompt 06): abstractions, model registry, intelligent router with cascading, circuit breaker with fallback, champion/challenger auto-promotion, dataset quality gate, training orchestrator contract, 9 foundation-model adapters (RMBG-2.0, SAM 2, Grounding DINO, Real-ESRGAN, GFPGAN, CodeFormer, LaMa, SDXL, ControlNet) + generic custom-model adapter
- ✅ Image Editing core: upload (presigned URL), confirm-upload, synchronous processing via `InferenceRouter` (incl. real circuit-breaker fallback), history, download (original + processed variants) — the first real (non-diagnostic) consumer of the AI Orchestrator
- ✅ Multi-Model Orchestration Engine (Prompt 06 Part 2): request/complexity analysis, policy-driven Decision Engine (GPU load, historical success rate, latency/quality/cost preferences), real DAG workflow manager with inter-step context passing, per-request confidence-based fallback, model residency (warm-up) tracking, OOM-specific error handling — all verified by live execution
- ✅ Dataset Lifecycle (Prompt 06 Part 3): sanitization engine with **real, executed** blur detection and perceptual hashing, active learning selector, Bronze/Silver/Gold catalog, teacher-student annotation service, dataset version manager (content-hash default + DVC-CLI alternative), local storage client
- ✅ Frontend upload/editor UI: drag-and-drop upload, image gallery, task selection, processing status polling, download (original + processed) — the frontend consumer the `images` API was missing since Phase 3

## Pending Modules

- ⏳ Batch Processing (job orchestration, progress streaming, queue-based multi-image processing built on `ProcessImageUseCase`) — Phase 4
- ⏳ Billing & Usage (plans, credits, metering, payment provider) — Phase 5
- ⏳ Workspace & Collaboration (organizations, teams, roles, brand templates) — Phase 6
- ⏳ AI/ML Pipeline real execution: actually running the adapters against GPU + real weights, implementing a concrete `Trainer` for the first custom model, and the byte-level write of processing results to object storage — Phase 7. The orchestration *logic* and the imaging *state machine* around this are already built and tested; what's missing is GPU infrastructure, downloaded weights, and real training data
- ⏳ Real `PrivacyScrubber` (face/plate detection via Grounding DINO) — currently an honest no-op; needs Phase 7's GPU execution to be real
- ⏳ Event-driven dataset ingestion (auto-trigger sanitization + annotation on upload via Redis) — needs Phase 4's queue infrastructure
- ⏳ Trust & Safety, Developer Platform (API keys, webhooks), Admin & Support — Phase 8
- ⏳ Hardening (Kubernetes/IaC, load testing, encrypted-at-rest MFA secrets, rehearsed DR drill, retraining-scheduler daemon deployment) — Phase 9
- ⏳ MFA enrollment UI (account settings screen for enabling/confirming MFA) — no dashboard/settings area exists yet to host it; the backend API and login-time MFA *challenge* UI are both done, only the enrollment screen is outstanding

## Current Architecture Status

| Layer | Status |
|---|---|
| Backend | Modular monolith skeleton fully wired; two bounded contexts (Identity & Access, Image Editing) fully implemented end-to-end, plus the cross-cutting AI Orchestrator (`core/ai_orchestrator`); five more contexts exist as empty, import-ready packages |
| Frontend | App Router structure, design system, providers, landing page, and full login/register/MFA-challenge UI implemented; no editor/upload UI yet — the backend's `images` API has no frontend consumer built yet |
| AI | Orchestration framework fully implemented and tested; 9 foundation-model adapters written (real code, unexecuted — no GPU/weights). Worker process boots, verifies DB/Redis connectivity, idles. No model actually loaded/serving yet |
| Infrastructure | Docker + Docker Compose complete for local dev. No Kubernetes/Terraform yet (Phase 9) |
| Storage | MinIO wired into Docker Compose and settings; `S3ObjectStorageClient` (boto3) implemented and used by the `images` bounded context — real code, unexecuted against a live bucket in this sandbox (no network egress) |
| Deployment | No deployed environment exists; CI validates builds but does not deploy anywhere yet |

## Database Status

**Tables:** `users`, `refresh_tokens`, `images`, `processing_jobs`
**Migrations:** `0001_create_users_and_refresh_tokens`, `0002_create_images_and_processing_jobs` (head)
**Seeds:** None yet — no seed data has been needed; will be added once there's a specific dev-onboarding need for pre-populated data.
**Relationships:** `refresh_tokens.user_id` → `users.id` (CASCADE); `images.owner_id` → `users.id` (CASCADE); `processing_jobs.image_id` → `images.id` (CASCADE)
**Indexes:** `users.email` (unique constraint, doubles as lookup index); `refresh_tokens.user_id`, `images.owner_id`, `processing_jobs.image_id` (plain indexes); `images.storage_key` (unique constraint)

## API Status

**Completed:**
- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`
- `POST /api/v1/auth/logout`
- `GET /api/v1/auth/me`
- `POST /api/v1/auth/mfa/enable`
- `POST /api/v1/auth/mfa/confirm`
- `GET /api/v1/health/live`, `GET /api/v1/health/ready`
- `GET /metrics` (Prometheus)
- `GET /api/v1/ai/models`, `GET /api/v1/ai/route`, `POST /api/v1/ai/promote` (admin-only) — diagnostics only
- `POST /api/v1/images/upload-url`, `POST /api/v1/images/{id}/confirm-upload`, `POST /api/v1/images/{id}/process`, `GET /api/v1/images`, `GET /api/v1/images/{id}`, `GET /api/v1/images/{id}/download-url` — the first user-facing endpoints calling `InferenceRouter.route()`
- Frontend BFF routes: `POST /api/auth/{register,login,refresh,logout}`, `GET /api/auth/me` (proxy to backend with cookie-based refresh-token handling)

**Pending:** everything under `batch`, `workspaces`, `billing`, `developer`, `admin` (Phases 4–8).

**Deprecated:** none yet.

## AI Status

- **Orchestration framework**: fully implemented and unit-tested — `ModelRegistry`, `InferenceRouter` (with cascading), `CircuitBreaker`, `ChampionChallengerComparator`/`AutoPromotionService`, `DatasetQualityGate`, `TrainingOrchestrator`. All verified by actual runtime execution in this sandbox (not just syntax checking), using fake models — see `backend/src/core/ai_orchestrator/README.md`.
- **Foundation model adapters**: 9 written (RMBG-2.0, SAM 2, Grounding DINO, Real-ESRGAN, GFPGAN, CodeFormer, LaMa, SDXL, ControlNet) plus a generic custom-model adapter, plus `PassthroughFallbackAdapter` (a real, honest circuit-breaker fallback for tasks with only one foundation model registered). Real integration code against each library's documented API; **not executed** in this sandbox (no GPU, no network for multi-GB weights).
- **Real feature consumer**: `images` bounded context's `ProcessImageUseCase` is the first non-diagnostic caller of `InferenceRouter.route()`, with a circuit breaker wired for `background_removal` (RMBG-2.0 primary + passthrough fallback).
- **Implemented models actually serving traffic:** none — no GPU worker with real weights exists yet; any `/images/{id}/process` call today will exercise the passthrough fallback since RMBG-2.0 has no real weights loaded in this environment.
- **Training status:** not started — `Trainer` is a defined contract; no concrete implementation exists for any architecture yet (correctly so — see the module README's honesty note about not faking a training loop).
- **Evaluation status:** not applicable until a real `Trainer` and dataset exist.
- **Deployment status:** registry config (`config/ai_models.yaml`) seeded with placeholder foundation-model entries (`status: champion`) and one `experimental` custom-model placeholder with no real weights.
- **Version numbers:** tracked per registry entry (see the YAML); nothing has served real traffic yet so these are placeholders pending Phase 7.

## Testing Status

| Type | Status |
|---|---|
| Unit tests | 30 Identity + 40 AI Orchestrator core + 35 Imaging + 40 Multi-Model Orchestration (request analysis, decision engine, DAG pipeline, confidence fallback, warm pool) + 30 Dataset Lifecycle (sanitization, active learning, catalog, version manager, annotation service, local storage) |
| Integration tests | 4 Identity + 5 Imaging + 5 AI diagnostics API, all against real SQL/HTTP execution |
| Runtime smoke tests | Every new Part 2/3 component was executed live in this sandbox against real Python, not just unit-tested on paper — including the **sanitization engine's blur detection and perceptual hashing run against real generated images** (genuinely verifiable without a GPU), and the full bootstrap wiring (registry + policy registry + decision engine + circuit breaker) end to end |
| E2E tests | Not started — current unit/integration tests exercise the same flows through use cases directly; a true black-box HTTP E2E suite is reasonable now that the frontend is a real second consumer of `/images/*` |
| AI validation | Not applicable — no real model/weights loaded yet (see AI Status) |
| Frontend tests | Not started — Vitest is installed but unused; the login/register forms and now the editor components are candidates, tracked as open work below |
| Coverage | Gate enforced at 80% in CI (`--cov-fail-under=80`); `core/ai_orchestrator/dataset` and `decision_engine.py`/`dag_pipeline.py`/`confidence_fallback.py`/`warm_pool.py`/`request_analysis.py` are NOT omitted (real, tested code) |

## Documentation Status

| Document | Status |
|---|---|
| Master README | ✅ Current |
| Module READMEs (backend, frontend, auth, AI orchestrator, images, dataset lifecycle) | ✅ Current |
| `docs/ARCHITECTURE.md` (Mermaid diagrams) | ✅ Current through Phase 3; Multi-Model Orchestration and Dataset Lifecycle are documented in their own module READMEs rather than duplicated into the top-level architecture doc (see Known Issues) |
| API documentation | ✅ Live via `/docs` and `/openapi.json`; endpoint summaries and error responses documented on every route |
| `TESTING.md`, `CONTRIBUTING.md`, `BACKUP_RECOVERY.md`, `monitoring/README.md` | ✅ Current |
| `CHANGELOG.md` | ✅ Current through v0.5.0 |
| `project-progress.md` (this file) | ✅ Current |

## Known Issues

**Fixed during this governance audit pass** (found by re-reading the full
repo per Governance Rule 2, before writing this file):
- `users.email` had both `unique=True` and `index=True` in the ORM model,
  which makes SQLAlchemy emit two separate indexes on Postgres (the unique
  constraint's own index, plus a redundant plain one). Fixed in both
  `src/models/identity.py` and migration `0001` — now a single unique
  constraint.
- Three blueprint-mandated frontend folders (`layouts/`, `shared/`,
  `frontend/app/api/`) and five feature-module folders under
  `frontend/features/` were empty with no tracked file — git does not
  track empty directories, so these would have silently vanished on a real
  `git clone`. Added `.gitkeep` files with a note explaining what each is
  reserved for.
- An orphaned `infrastructure/docker/` folder from the original Phase 1
  scaffold was never used (docker-compose files live at the repo root and
  under `monitoring/` instead) and wasn't referenced by any documentation.
  Removed as dead scaffolding rather than left to confuse future
  contributors about where deployment config belongs.
- Added a CI job (`migration-round-trip`) running `upgrade head` →
  `downgrade base` → `upgrade head` on every backend PR — previously,
  `BACKUP_RECOVERY.md` correctly flagged an untested `downgrade()` as a
  rollback plan that "reliably fails at the one moment it matters," but the
  check itself hadn't been built yet. It now has.

**Resolved during this audit pass:**
- `python-json-logger`'s v3 import path was flagged as unverifiable (no
  network access to `pip install` and test it directly). Verified instead
  against the package's official documentation: `from pythonjsonlogger.json
  import JsonFormatter` (used in `src/logging/logger.py`) is exactly
  correct for v3.0+. No change needed.

**Open (not yet fixed, tracked for a specific future phase):**
- MFA secrets (`users.mfa_secret`) are stored in plaintext. Documented
  in `backend/src/api/v1/auth/README.md`; fix scoped to Phase 9.
- Access tokens cannot be immediately revoked (stateless JWT design) — a
  logout or account deactivation only takes effect once the access token's
  own short expiry passes. Documented trade-off; a Redis-backed denylist
  would close this gap if the threat model ever requires it (Phase 9).
- No lint rule currently prevents `domain/` from importing FastAPI/SQLAlchemy
  — the layering rule is enforced by code review convention only. An
  import-linter config is a reasonable Phase 9 addition.
- No frontend tests exist yet (Vitest is installed but unused) — appropriate
  given Phase 1-2's frontend is a static landing page, but should not remain
  true once Phase 2's login/register UI is actually built.

**Technical debt, not urgent:**
- `backend/src/domain/identity/exceptions.py`'s `InvalidRefreshTokenError`
  is reused as a generic "token problem" error in a couple of call sites
  where a more specific error might aid client-side handling (e.g.,
  distinguishing "token expired" from "token revoked"). Not worth a new
  error code until a real client integration asks for that distinction.

**From this pass (AI Orchestrator + auth UI):**
- Foundation-model adapter code (RMBG-2.0, SAM 2, etc.) is real and written against each library's documented API, but genuinely **unverified against actual installed packages** — no network access to `pip install transformers`/`diffusers`/`sam2`/etc. in this sandbox. First real deployment should smoke-test each adapter's `_load()` against the pinned versions in `requirements-worker.txt` before trusting it in production.
- Model licensing fields in `config/ai_models.yaml` (e.g., RMBG-2.0's and CodeFormer's) reflect each model's *typical* public license terms based on public documentation, not a legal confirmation — verify actual commercial-use terms before serving production traffic, as flagged in `core/ai_orchestrator/README.md`.
- The retraining scheduler's decision logic (`should_run_now`) is real and tested, but no daemon actually calls it yet — needs a Celery beat / Kubernetes CronJob / APScheduler wiring decision in Phase 7 or 9.
- MFA enrollment (as opposed to the MFA *challenge* during login, which is fully built) has no frontend UI yet — there's no account settings screen to host it. The backend API (`/auth/mfa/enable`, `/auth/mfa/confirm`) has existed since Phase 2.

**From this pass (Phase 3, Image Editing core):**
- `ProcessImageUseCase` records a real `PredictionResult` and marks the job "succeeded" even when the circuit breaker fell back to `PassthroughFallbackAdapter` (confidence 0.0). This is a deliberate design choice (graceful degradation, not a hard failure — see `api/v1/images/README.md`'s Security Considerations). **Fixed in the following pass** — see below; the frontend now surfaces confidence explicitly rather than only status.
- The byte-level write of `result.output` to the `results/` storage key is not yet implemented — `result_storage_key` is allocated and returned, but nothing is actually written there yet. Explicitly documented as deferred to Phase 7 in the module README; flagging again here so it isn't mistaken for an oversight.
- `S3ObjectStorageClient` is real, correct boto3 code but has not been executed against a live MinIO/S3 endpoint in this sandbox (no network egress). First real deployment should smoke-test presigned URL generation and `head_object` against the actual configured endpoint.

**From this pass (Multi-Model Orchestration, Dataset Lifecycle, upload/editor UI):**
- Fixed the confidence-surfacing gap flagged above: `ImageOutput`/`ImageResponse` now carry `latest_job_confidence`; the editor's detail page and gallery card both show a low-confidence warning rather than only "Done."
- Caught and fixed before shipping: `/editor` is a top-level URL (route groups don't add path segments — `app/(dashboard)/editor/` renders at `/editor`, not `/dashboard/editor`), so `middleware.ts`'s original matcher (`/dashboard/:path*`, `/admin/:path*`) didn't actually protect it. Added `/editor/:path*`.
- `apiRequest`'s new 401-silent-refresh retry logic depends on `useAuthStore.getState()` being callable outside a React component — this is standard, correct Zustand usage, but worth knowing if the store implementation ever changes to something without a `getState()` static accessor.
- The `PrivacyScrubber` interface exists and is wired into `SanitizationEngine`, but `NoOpPrivacyScrubber` is what actually runs — stated plainly in both the code and the dataset module's README so it's never mistaken for real PII protection.
- `AVAILABLE_TASKS` in the frontend's `TaskSelector` lists three tasks, but only `background_removal` has a circuit breaker (and therefore graceful degradation) wired up in `bootstrap.py`. The other two (`upscaling`, `face_restoration`) will currently return a `failed` job — an honest, correct behavior (no GPU/weights exist), but worth wiring circuit breakers for those too once they're prioritized, following the exact pattern `_wire_background_removal_circuit_breaker` establishes.

## Next Phase

**Phase 4: Batch Processing**

- **Objectives:** allow a user to submit multiple images for the same AI
  task in one request, track per-item progress, and get notified (polling
  or webhook) when the whole batch completes — building on top of
  `ProcessImageUseCase` rather than duplicating its logic.
- **Deliverables:** `batch` bounded context (domain entities for
  `BatchJob`/`BatchItem`), a real queue consumer in
  `backend/src/workers/main.py` (currently just idles — this is where it
  starts actually pulling jobs), Redis-backed job enqueueing from the API,
  progress-query endpoint, corresponding migration, module README, unit +
  integration tests, updated ERD and a new Mermaid diagram in
  `docs/ARCHITECTURE.md` for the queue-based flow (distinct from Phase 3's
  synchronous sequence diagram), and a frontend batch-upload UI.
- **Dependencies:** Image Editing (Phase 3, done) for the per-image
  processing logic; Redis (already wired since Phase 1) for the queue;
  Multi-Model Orchestration (this pass, done) if batch wants
  `route_with_policy`'s cost-optimized mode for large batches.
- **Worth deciding before starting:** whether the queue consumer should
  call `ProcessImageUseCase` directly (reusing it as-is, processing one
  item at a time from the queue) or whether batch's per-item semantics
  (partial-batch failure handling, retry policy) warrant a distinct
  use case that wraps it. Flagging now rather than defaulting silently.
- **Also worth considering:** wiring circuit breakers for `upscaling` and
  `face_restoration` (flagged above) before or alongside Phase 4, since
  batch processing makes partial failures more visible and more costly to
  not handle gracefully than Phase 3's single-image flow did.
