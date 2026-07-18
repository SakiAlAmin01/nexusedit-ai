# Testing Strategy

## Testing pyramid

```mermaid
flowchart TB
    E2E["E2E Tests (few - full user journeys)"]
    Integration["Integration Tests (some - real DB, real repositories)"]
    Unit["Unit Tests (many - domain rules, use cases, services)"]
    Unit --> Integration --> E2E
```

- **Unit tests** (`backend/tests/unit/`): pure business logic — domain value
  objects, use cases (against in-memory fake repositories), and
  infrastructure services (password hashing, JWT, TOTP) tested in isolation.
  No database, no network. Fast enough to run on every save.
- **Integration tests** (`backend/tests/integration/`): real SQLAlchemy
  repositories against a real database — SQLite in-memory locally for
  speed, PostgreSQL in CI to catch dialect-specific behavior before it
  reaches production.
- **End-to-end tests**: simulate full user journeys (register → login →
  use the product → ...) through the actual HTTP API and, eventually, the
  UI. **Not yet implemented** — see "What's deferred" below for why.

## Coverage target

80% minimum on business logic (domain + application layers), enforced in CI
via `pytest --cov=src --cov-fail-under=80`. The coverage config
(`backend/pyproject.toml`, `[tool.coverage.run]`) excludes bounded-context
packages that are still empty placeholders for unbuilt phases (see the
root README's Phase Roadmap) — an empty `__init__.py` isn't "untested code,"
it's not-yet-written code, and shouldn't be counted against the gate.

Run coverage locally:
```bash
cd backend
pytest --cov=src --cov-report=term-missing --cov-fail-under=80
```

## Running tests

```bash
# All backend tests
cd backend && pytest

# Just unit tests (fast, no DB)
pytest tests/unit

# Just integration tests
pytest tests/integration

# A single module
pytest tests/unit/identity/test_login_user.py -v
```

```bash
# Frontend: lint + type-check (no test runner configured yet - see below)
cd frontend && pnpm lint && pnpm typecheck
```

## What's implemented today (Phase 1-3 + AI Orchestrator + Multi-Model Orchestration + Dataset Lifecycle)

| Layer | Coverage |
|---|---|
| Health checks | Liveness + correlation-ID propagation |
| Identity | Domain, use cases, security services, repositories — see prior entries |
| AI Orchestrator core | Registry, router (direct/cascade/circuit-breaker/policy-driven), circuit breaker, promotion, quality gate, training orchestrator |
| Multi-Model Orchestration (Prompt 06 Part 2) | Request analysis, Decision Engine (latency/quality/cost-optimized scoring, GPU congestion), Policy Registry YAML loading, DAG pipeline (real inter-step context passing), per-request confidence fallback, model residency tracking, OOM-specific error detection — all additionally verified by live execution |
| Dataset Lifecycle (Prompt 06 Part 3) | **Sanitization engine run against real generated images** (blur ranking, perceptual-hash duplicate/near-duplicate detection, resolution rejection — genuinely executed, not mocked), active learning disposition/ranking, Bronze/Silver/Gold catalog, teacher-student annotation service, content-hash dataset versioning, local storage client |
| Imaging | Upload/confirm/process (incl. real circuit-breaker fallback)/get/list/download-url use cases; repositories against real SQL |

## What's deferred, and why

Writing tests for features that don't exist yet would mean either testing
nothing meaningful or testing mocks of mocks. Each of these lands with its
corresponding feature phase, tested against real implementation:

| Test category | Lands in | Why it's not here yet |
|---|---|---|
| E2E: image upload, AI processing, download | Phase 3+ (unit-tested now; true E2E through a real HTTP client + real DB is a reasonable Phase 4 addition alongside batch) | Current tests cover the same flow through use cases directly (see Imaging use cases above), which exercises the same logic without HTTP/process overhead; a true black-box E2E suite is still worth adding once there's a second consumer (the frontend) actually calling these endpoints |
| E2E: subscription purchase, payment flow | Phase 5 | No billing integration exists yet |
| E2E: admin dashboard operations | Phase 8 | No admin API exists yet |
| AI adapter execution tests (does `RmbgAdapter` actually produce a correct mask, etc.) | Phase 7 | No GPU/weights in this environment; the adapters are real code, verified against each library's documented API by reading, not by running — see `core/ai_orchestrator/README.md` |
| AI validation testing (accuracy, IoU, Dice, PSNR/SSIM, inference time, GPU memory) | Phase 7 | No model is actually loaded yet — these metrics are meaningless against adapters that raise `ModuleNotFoundError` for torch in this environment |
| Performance/load benchmarking (RPS, throughput under load) | Ongoing from Phase 3 onward | A load test against health/auth/a synchronous single-image process endpoint wouldn't represent real production usage patterns; a starter Locust script is included at `backend/benchmarks/locustfile.py` for exercising what exists today, but full benchmark *reports* are meaningful once there's a representative workload |
| Regression testing against prior model versions | Phase 7 | No model versions exist yet |
| Frontend component/unit tests (Vitest) | As feature UI ships | `vitest` is in `package.json` but no test files exist yet — the login/register forms (Phase 2) are the first real candidate |

## Regression testing policy

Whenever a use case or API contract changes:

1. Existing tests for that module must still pass — a change that requires
   editing an existing test's *assertions* (not just its setup) needs a note
   in the PR description explaining the intentional behavior change.
2. New behavior gets new tests in the same PR, not a follow-up.
3. Coverage must not drop below the 80% gate; CI blocks the merge otherwise.
4. Once Phase 7 introduces AI models, model regressions (accuracy/IoU/etc.
   dropping vs. the previous version) will block deployment the same way a
   failing test does today — that pipeline is designed alongside Phase 7's
   implementation, not before, since it depends on the actual model
   evaluation harness.
