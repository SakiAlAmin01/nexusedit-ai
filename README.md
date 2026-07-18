# NexusEdit AI

An enterprise-grade AI background-removal and image-editing platform. This
repository is the engineering implementation of four source-of-truth design
documents, in priority order:

1. **PRD** — `NexusEdit_AI_PRD_Blueprint.md` (product scope, personas, features, NFRs)
2. **System Architecture** — `NexusEdit_AI_System_Architecture_Blueprint.md` (service boundaries, stack, data model, API contracts)
3. **AI/ML Architecture** — `NexusEdit_AI_ML_Architecture_Blueprint.md` (model pipeline, inference strategy)
4. **UI/UX Design** — `NexusEdit_UIUX_Design_Blueprint.md` (design system, component library)

If code and a blueprint ever disagree, the blueprint wins — open an issue
rather than silently deviating.

## Documentation map

This README is the entry point; deeper documentation lives alongside the
code it describes:

| Document | Covers |
|---|---|
| [`project-progress.md`](project-progress.md) | **Start here for current status.** Single source of truth for what's built, tested, and pending — updated every phase |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | System/auth/CI/ERD/deployment diagrams, architectural decisions & trade-offs |
| [`backend/README.md`](backend/README.md) | Backend layering, folder structure, dependencies |
| [`frontend/README.md`](frontend/README.md) | Frontend architecture, design system usage |
| [`backend/src/api/v1/auth/README.md`](backend/src/api/v1/auth/README.md) | Identity & Access module: API reference, security considerations, troubleshooting |
| [`backend/src/core/ai_orchestrator/README.md`](backend/src/core/ai_orchestrator/README.md) | AI Orchestrator: hybrid architecture philosophy, what's real vs. contract, adapter reference, Decision Engine, DAG pipelines |
| [`backend/src/core/ai_orchestrator/dataset/README.md`](backend/src/core/ai_orchestrator/dataset/README.md) | Dataset Lifecycle: sanitization, active learning, Bronze/Silver/Gold catalog, versioning |
| [`backend/src/api/v1/images/README.md`](backend/src/api/v1/images/README.md) | Image Editing module: upload/process/download workflow, what's real vs. deferred to Phase 7 |
| [`TESTING.md`](TESTING.md) | Testing pyramid, coverage policy, what's tested vs. deferred |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Branching, commits, PR process, onboarding |
| [`BACKUP_RECOVERY.md`](BACKUP_RECOVERY.md) | Backup scripts, RTO/RPO targets, DR & rollback procedures |
| [`monitoring/README.md`](monitoring/README.md) | Observability stack, alert threshold recommendations |
| [`CHANGELOG.md`](CHANGELOG.md) | Version history |

## Architecture at a glance

A **modular monolith** Core API (FastAPI) organized as strict, independently
testable bounded contexts (Identity & Access, Image Editing, Batch
Processing, Billing & Usage, Workspace & Collaboration, Trust & Safety,
Developer Platform, Admin & Support), with the GPU inference layer split out
as its own service from day one since it scales on queue depth, not request
volume.

```
nexusedit-ai/
├── backend/          FastAPI Core API + GPU worker pool (Clean Architecture / DDD-lite)
├── frontend/         Next.js 15 App Router (feature-module frontend)
├── monitoring/       Prometheus + Grafana + Loki observability stack (optional overlay)
├── docs/             Architecture documentation and diagrams
├── .github/workflows/ CI: lint, type-check, test, build, dependency + secret scanning
└── docker-compose.yml Local dev: Postgres, Redis, MinIO, backend, worker, frontend
```

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for diagrams of every
major flow, and each module's own README for per-layer responsibilities.

## Prerequisites

- Docker & Docker Compose
- Python 3.12+ (for local backend dev outside Docker)
- Node.js 20+ and pnpm 9+ (for local frontend dev outside Docker)

## Quickstart

```bash
# 1. Configure environment
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local

# 2. Boot the full stack
docker compose up --build

# 3. Apply database migrations
docker compose exec backend alembic upgrade head

# 4. Verify
curl http://localhost:8000/api/v1/health/ready
open http://localhost:3000
```

Optional observability stack (Prometheus/Grafana/Loki):
```bash
docker compose -f docker-compose.yml -f monitoring/docker-compose.monitoring.yml up --build
```

## Local development without Docker

**Backend:**
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn main:app --reload
```

**Frontend:**
```bash
cd frontend
pnpm install
pnpm dev
```

## Environment variables

Full reference with defaults and descriptions:
`backend/.env.example` (API/auth/DB/Redis/storage config) and
`frontend/.env.example` (API base URL). Every variable is typed and
validated at startup via `backend/src/config/settings.py` — the app will
fail fast with a clear error if a required value is missing or malformed,
rather than failing confusingly at first use.

## Testing

See [`TESTING.md`](TESTING.md) for the full strategy. Quick reference:

```bash
# Backend: unit + integration tests, coverage gate at 80%
cd backend && pytest --cov=src --cov-fail-under=80

# Frontend: lint + type-check
cd frontend && pnpm lint && pnpm typecheck
```

## Performance benchmarking

`backend/benchmarks/locustfile.py` load-tests the currently-implemented API
surface:
```bash
cd backend && locust -f benchmarks/locustfile.py --host http://localhost:8000
```
See [`TESTING.md`](TESTING.md) for what's benchmarked today vs. deferred to
later phases (AI inference benchmarking needs Phase 7's model integration
to mean anything).

## Database migrations

```bash
cd backend
alembic revision --autogenerate -m "describe your change"
alembic upgrade head
```

## AI Orchestrator, model training, and evaluation

The AI orchestration framework (registry, intelligent router, cascading,
circuit-breaker fallback, and automated champion/challenger promotion) is
**fully implemented and tested** — see
[`backend/src/core/ai_orchestrator/README.md`](backend/src/core/ai_orchestrator/README.md)
for the full picture, including a direct table of what's real versus what's
a not-yet-executed contract.

**Not yet applicable:** actually running any adapter against a GPU with
real downloaded weights, and implementing a concrete training loop for a
custom model. The GPU worker pool (`backend/src/workers/`) boots, verifies
its dependencies, and idles — Phase 7 is where real weights, a real
dataset, and real training data turn the framework above into a live
inference/training system. Dataset preparation, annotation, and model
export documentation will be written then, against the actual pipeline
built at that point, rather than speculatively now.

## Production deployment

**Not yet applicable.** No Kubernetes manifests or infrastructure-as-code
exist yet — see `docs/ARCHITECTURE.md`'s Deployment Architecture section
for the target topology and why it's deferred to Phase 9.

## Monitoring & backup

See [`monitoring/README.md`](monitoring/README.md) for the observability
stack and alert threshold recommendations, and
[`BACKUP_RECOVERY.md`](BACKUP_RECOVERY.md) for backup scripts and recovery
procedures.

## Security practices

- All passwords bcrypt-hashed; JWT access/refresh tokens with rotation and
  revocation (see `backend/src/api/v1/auth/README.md`).
- Structured logging never includes passwords, tokens, or secrets (see
  `backend/src/logging/logger.py` — only whitelisted fields are logged).
- Dependency and secret scanning run weekly and on every PR (`.github/workflows/security.yml`).
- Known current limitation: MFA secrets are stored unencrypted in Phase 2;
  see the auth module README's Security Considerations for the tracked
  Phase 9 fix. Documenting this openly is deliberate — an accurate account
  of current gaps is more useful than a document that pretends they don't exist.

## API documentation

Interactive Swagger UI at `/docs`, OpenAPI spec at `/openapi.json`, whenever
the API is running. This is the authoritative source for request/response
schemas — module READMEs describe behavior and error codes, not exact wire format.

## Troubleshooting & FAQ

See each module's README ("Common Errors & Troubleshooting" section) for
issues specific to that module. General:

**Q: `docker compose up` fails on the `backend` service.**
Check `docker compose logs backend` — most commonly a missing `.env` file
(copy from `.env.example`) or Postgres not yet healthy (compose's
`depends_on: condition: service_healthy` should handle this, but a slow
first boot can still race).

**Q: How do I reset my local database?**
`docker compose down -v` removes volumes (including Postgres data), then
`docker compose up --build` and re-run migrations.

## Contribution guide

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for branching strategy, commit
conventions, PR guidelines, and the code review process.

## License

Proprietary — all rights reserved. (Replace with your actual license choice
before any external distribution; not specified in the source blueprints.)

## Phase roadmap

This project is built incrementally; each phase is fully implemented, tested,
and documented before the next begins.

| Phase | Scope | Status |
|---|---|---|
| 1 | Project foundation & scaffolding — folder structure, config, logging, error handling, DB/Redis wiring, health-check vertical slice, CI/CD, Docker | ✅ Complete |
| 2 | Identity & Access — backend (users, JWT + refresh, MFA, RBAC) and frontend (login/register UI, MFA challenge, BFF auth pattern, route protection) | ✅ Complete |
| — | **AI Orchestrator foundation (Prompt 06 Part 1)** — registry, router, cascading, circuit breaker, champion/challenger auto-promotion, dataset quality gate, training-orchestrator contract, 9 foundation-model adapters | ✅ Framework complete; real GPU execution pending Phase 7 |
| 3 | Image Editing core — upload, presigned URLs, synchronous processing via `InferenceRouter`, history, download, **and frontend upload/editor UI** | ✅ Complete |
| — | **Multi-Model Orchestration Engine (Prompt 06 Part 2)** — request analysis, policy-driven Decision Engine, DAG workflow manager, per-request confidence fallback, model residency tracking, OOM-aware error handling | ✅ Complete, verified by live execution |
| — | **Dataset Lifecycle (Prompt 06 Part 3)** — sanitization (real blur/dedup), active learning, Bronze/Silver/Gold catalog, teacher-student annotation, dataset versioning | ✅ Framework complete; real PII scrubbing + event-driven triggering pending Phase 4/7 |
| 4 | Batch Processing — job orchestration, per-item status, progress streaming | Not started |
| 5 | Billing & Usage — plans, credits, metering, payment provider integration | Not started |
| 6 | Workspace & Collaboration — organizations, teams, roles, brand templates | Not started |
| 7 | AI/ML Pipeline — real GPU execution of the adapters built above, first concrete `Trainer` implementation, real training data, real result-byte persistence, real PII scrubbing | Not started |
| 8 | Trust & Safety, Developer Platform (API keys), Admin & Support | Not started |
| 9 | Hardening — load testing, security review, Kubernetes/IaC, encrypted-at-rest MFA secrets, retraining-scheduler daemon, observability dashboards for Phase 4-7 subsystems, rehearsed DR runbook | Not started |

## What's deliberately not built yet

Per the incremental development strategy, feature bounded contexts not yet
reached (batch, billing, workspaces, developer, admin) exist as their
correct folder locations with package markers only — no business logic.
The GPU worker pool boots, verifies its dependencies, and idles; real
weights, real training data, real PII scrubbing, and the byte-level
persistence of AI results land in Phase 7. Kubernetes manifests, a
rehearsed disaster-recovery drill, and encrypted-at-rest MFA secrets are
explicitly deferred to Phase 9. Everything through Phase 3 plus the Multi-
Model Orchestration Engine and Dataset Lifecycle (Prompt 06 Parts 1-3) is
complete, including the frontend upload/editor UI — and every piece of
logic that doesn't require a GPU (routing, decision-making, circuit
breaking, blur detection, perceptual hashing, dataset cataloging) was
verified by actual execution in this sandbox, not merely syntax-checked.
