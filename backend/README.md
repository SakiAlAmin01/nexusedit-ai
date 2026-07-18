# Backend — Core API & GPU Worker Pool

## Module Purpose

The FastAPI Core API (request/response, business logic, persistence) and
the GPU worker pool (async job processing) that together implement every
bounded context in the System Architecture Blueprint.

## Responsibilities

- Serve the versioned REST API under `/api/v1`.
- Own all business logic and data persistence (PostgreSQL via async SQLAlchemy).
- Enforce authentication/authorization on every protected route.
- Process asynchronous, potentially GPU-bound jobs (image processing) via a
  separately-deployed worker pool consuming from Redis.

## Internal Architecture

Clean Architecture, enforced per bounded context (see
`docs/ARCHITECTURE.md` for the full rationale):

```
api/            HTTP layer only — route handlers, request/response mapping, DI wiring
application/    Use cases — one class per business operation, framework-agnostic
domain/         Entities, value objects, repository interfaces, domain exceptions — zero framework imports
infrastructure/ Concrete implementations: DB repositories, security services, storage, queue, payment/AI provider adapters
models/         SQLAlchemy ORM models
validators/     Pydantic request/response schemas
middleware/     Cross-cutting HTTP concerns (correlation ID, error handling)
config/         Environment-driven settings
logging/        Structured JSON logging setup
exceptions/     Shared domain-agnostic exception base classes
utilities/      Small stateless helpers (e.g., response envelope builders)
events/         Domain event definitions (introduced as needed — currently empty)
jobs/           Scheduled/cron-style job definitions (introduced as needed — currently empty)
workers/        Long-running worker process entrypoints
helpers/        Grab-bag for small cross-cutting helpers that don't warrant their own module
```

Each bounded context (`auth`, `images`, `batch`, `workspaces`, `billing`,
`developer`, `admin`) gets its own subpackage under `api/v1/`, `domain/`,
and `application/` as it's implemented. See each bounded context's own
README once it exists (e.g., `src/api/v1/auth/README.md`) for
module-specific detail — this file covers the shared architecture only.

## Dependencies

See `requirements.txt` (API) and `requirements-worker.txt` (GPU worker,
extends the API's requirements with `torch`/`onnxruntime-gpu`/etc.). Core
choices: FastAPI, SQLAlchemy (async) + asyncpg, Redis, Alembic. Full
justification for each is in the AI/ML and System Architecture Blueprints.

## Configuration

All configuration is environment-variable driven via `src/config/settings.py`
(pydantic-settings). See `.env.example` for every variable and its purpose.
Never hardcode a config value anywhere else in the codebase — add it to
`Settings` instead, even if only one module uses it today.

## Public APIs

Live OpenAPI/Swagger documentation at `/docs` (and machine-readable spec at
`/openapi.json`) whenever the API is running — the authoritative source for
request/response schemas. Prometheus metrics at `/metrics`.

## Common Errors & Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `503` from `/api/v1/health/ready` | Postgres or Redis not running / wrong connection string | Check `docker compose ps`; verify `DATABASE_URL`/`REDIS_URL` in `.env` |
| `ModuleNotFoundError` on startup | Dependencies not installed, or wrong Python version | `pip install -r requirements.txt`; requires Python 3.12+ |
| Alembic complains about multiple heads | Two migrations created from the same parent on different branches | Run `alembic merge heads` to create a merge migration |
| Tests pass locally but fail in CI | Local SQLite integration tests hid a Postgres-specific issue | Run tests against a local Postgres via `docker compose up postgres` and point `DATABASE_URL` at it before assuming CI is wrong |

## Maintenance Guide

- Adding a new bounded context: create its `api/v1/<name>/`,
  `domain/<name>/`, `application/<name>/` packages (folders already exist
  as empty placeholders for the contexts named in the System Architecture
  Blueprint), wire its router into `src/api/v1/router.py`, add its models
  to `migrations/env.py`'s model-import block, and write a module README
  following the pattern in `src/api/v1/auth/README.md`.
- Never import SQLAlchemy, FastAPI, or Pydantic into `domain/` — this is
  the one rule that, if violated, unwinds the main benefit of this
  architecture (business logic unit-testable without infrastructure).

## Future Extension Points

See the root `README.md`'s Phase Roadmap for what's planned in each
bounded context.
