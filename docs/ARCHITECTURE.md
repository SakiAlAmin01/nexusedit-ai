# Architecture

This document explains *why* the system is shaped the way it is, and shows
the request/data flows that exist today. It is kept in sync with the
implementation as each phase lands — diagrams for unbuilt subsystems are
intentionally omitted rather than speculative (see each section's status
note).

## 1. System Architecture (current: Phase 1–2)

```mermaid
flowchart TB
    subgraph Client
        Web["Next.js Frontend"]
    end

    subgraph Core["Core API (FastAPI, modular monolith)"]
        Auth["Identity & Access\n(Phase 2 - implemented)"]
        Images["Image Editing\n(Phase 3 - implemented)"]
        Batch["Batch Processing\n(Phase 4 - planned)"]
        Billing["Billing & Usage\n(Phase 5 - planned)"]
    end

    subgraph AICore["AI Orchestrator (core/ai_orchestrator)"]
        Router["InferenceRouter + CircuitBreaker\n(implemented, unit-tested)"]
        Registry["ModelRegistry\n(implemented)"]
        Adapters["Foundation model adapters\n(real code, GPU execution pending Phase 7)"]
    end

    subgraph Data["Data & Infrastructure"]
        PG[(PostgreSQL)]
        Redis[(Redis)]
        S3[(Object Storage: S3 / MinIO)]
    end

    Worker["GPU Worker Pool\n(boots + idles - Phase 7 adds real inference)"]

    Web -->|REST /api/v1| Core
    Auth --> PG
    Auth --> Redis
    Images --> PG
    Images --> S3
    Images --> AICore
    Router --> Registry
    Router --> Adapters
    Core -.->|queues jobs, Phase 4+| Redis
    Redis -.->|Phase 4+| Worker
    Worker -.->|Phase 7| Adapters
```

**Why a modular monolith, not microservices from day one:** per the System
Architecture Blueprint, splitting into services before there's a scaling or
team-ownership reason to creates network-call overhead and deployment
complexity with no offsetting benefit at this stage. Bounded contexts are
still strictly separated in code (see folder structure below), so extracting
any one into its own service later is a deployment change, not a rewrite.
The GPU worker pool is the one exception, split out immediately because it
scales on a completely different axis (queue depth / GPU availability) than
the request-driven API.

## 2. Authentication Flow (Phase 2 — implemented)

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Auth API
    participant DB as PostgreSQL

    C->>A: POST /auth/register (email, password, full_name)
    A->>DB: INSERT user (bcrypt-hashed password)
    A-->>C: 201 (id, email, full_name, role)

    C->>A: POST /auth/login (email, password, mfa_code?)
    A->>DB: SELECT user WHERE email = ?
    alt password invalid
        A-->>C: 401 INVALID_CREDENTIALS
    else MFA enabled, no code supplied
        A-->>C: 401 MFA_REQUIRED
    else valid
        A->>DB: INSERT refresh_token (jti, expiry)
        A-->>C: 200 (access_token, refresh_token)
    end

    Note over C,A: Access token used as Bearer auth on every subsequent request.

    C->>A: POST /auth/refresh (refresh_token)
    A->>DB: SELECT refresh_token WHERE jti = ? AND revoked_at IS NULL
    A->>DB: UPDATE refresh_token SET revoked_at = now() (rotation)
    A->>DB: INSERT new refresh_token
    A-->>C: 200 (new access_token, new refresh_token)
```

Full endpoint-level detail (request/response schemas, error codes) lives in
`backend/src/api/v1/auth/README.md` and in the live OpenAPI docs at `/docs`
once the API is running.

## 3. Image Processing Pipeline (Phase 3 — implemented, synchronous)

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Images API
    participant S3 as Object Storage
    participant R as InferenceRouter
    participant M as AI Model (+ circuit breaker fallback)
    participant DB as PostgreSQL

    C->>A: POST /images/upload-url
    A->>DB: INSERT image (status=pending_upload)
    A-->>C: presigned PUT URL
    C->>S3: PUT file directly (bytes never touch the API)

    C->>A: POST /images/{id}/confirm-upload
    A->>S3: HEAD object (verify it really exists)
    A->>DB: UPDATE image SET status=uploaded

    C->>A: POST /images/{id}/process {task_type}
    A->>DB: INSERT processing_job (status=pending)
    A->>DB: UPDATE image SET status=processing
    A->>S3: presigned GET URL for the original
    A->>R: route(InferenceRequest)
    R->>M: predict() [circuit breaker falls back on failure]
    M-->>R: PredictionResult (output, confidence)
    R-->>A: PredictionResult
    A->>DB: UPDATE processing_job (status, model_used, confidence)
    A->>DB: UPDATE image SET status=completed|failed
    A-->>C: job outcome

    C->>A: GET /images/{id}/download-url?variant=processed
    A->>S3: presigned GET URL for the result
    A-->>C: download URL
```

**What's real vs. deferred:** every step above executes today except one —
the actual byte-level write of the AI model's output to the `results/`
storage key, which depends on each adapter's concrete output format and is
deferred to Phase 7 alongside real adapter execution (no GPU/weights exist
in this environment yet — see `backend/src/core/ai_orchestrator/README.md`
and `backend/src/api/v1/images/README.md`'s Internal Workflow section for
the full explanation). The job/image state machine, ownership checks, and
circuit-breaker fallback behavior are all real and were verified by actual
execution, not just unit tests.

**Batch processing (Phase 4)** builds a queue-based version of the
`process` step above for multi-image jobs with progress streaming — this
diagram's synchronous request/response shape is Phase 3's deliberate scope,
not the final architecture for high-volume processing.

## 4. CI/CD Pipeline (implemented)

```mermaid
flowchart LR
    PR["Pull Request"] --> Lint["Lint + Type Check\n(ruff, mypy / eslint, tsc)"]
    Lint --> Test["Unit + Integration Tests\n(pytest --cov, coverage gate 80%)"]
    Test --> Build["Docker Build Validation"]
    Build --> Security["Dependency Audit + Secret Scan\n(pip-audit, pnpm audit, gitleaks)"]
    Security --> Merge["Merge to main"]
```

See `.github/workflows/backend-ci.yml`, `frontend-ci.yml`, and
`security.yml` for the exact jobs.

## 5. Entity-Relationship Diagram (current: Phase 3)

```mermaid
erDiagram
    USERS ||--o{ REFRESH_TOKENS : issues
    USERS ||--o{ IMAGES : uploads
    IMAGES ||--o{ PROCESSING_JOBS : has
    USERS {
        uuid id PK
        string email UK
        string hashed_password
        string full_name
        string role
        bool is_active
        bool is_email_verified
        bool mfa_enabled
        string mfa_secret
        datetime created_at
        datetime last_login_at
    }
    REFRESH_TOKENS {
        uuid jti PK
        uuid user_id FK
        datetime expires_at
        datetime created_at
        datetime revoked_at
    }
    IMAGES {
        uuid id PK
        uuid owner_id FK
        string original_filename
        string content_type
        int size_bytes
        string storage_key UK
        string status
        datetime created_at
    }
    PROCESSING_JOBS {
        uuid id PK
        uuid image_id FK
        string task_type
        string status
        string model_used
        float confidence
        string result_storage_key
        string error_message
        datetime created_at
        datetime completed_at
    }
```

This grows with each phase — Phase 5 adds `plans`/`subscriptions`/`usage_records`,
Phase 6 adds `organizations`/`memberships`, etc. Each phase's migration
updates this diagram in the same PR.

## 6. Deployment Architecture (target topology — not yet built)

```mermaid
flowchart TB
    subgraph Internet
        User[User Browser]
    end

    subgraph Edge
        CDN["CDN / Static Assets"]
        LB["Load Balancer"]
    end

    subgraph K8s["Kubernetes Cluster"]
        FE["Frontend Pods (Next.js, autoscaled)"]
        API["Core API Pods (FastAPI, autoscaled on CPU/RPS)"]
        GPU["GPU Worker Pods (autoscaled on queue depth)"]
    end

    subgraph Managed["Managed Data Services"]
        RDS[(PostgreSQL: primary + read replica)]
        ElastiCache[(Redis)]
        S3Bucket[(S3 / Object Storage)]
    end

    User --> CDN
    User --> LB
    LB --> FE
    LB --> API
    API --> RDS
    API --> ElastiCache
    API --> S3Bucket
    API -->|enqueue| ElastiCache
    ElastiCache -->|dequeue| GPU
    GPU --> S3Bucket
```

**Status:** this is the target production topology from the System
Architecture Blueprint, not something this repository deploys yet — no
Kubernetes manifests or Terraform exist in Phase 1–2. They're scoped for
Phase 9 (Hardening & Production Readiness), once there's a real workload to
size the cluster against. Building Kubernetes manifests for a monolith with
one working endpoint would be premature infrastructure with nothing to
validate it against.

## Architectural decisions and their trade-offs

| Decision | Rationale | Trade-off accepted |
|---|---|---|
| Modular monolith over microservices | Faster iteration, no premature network boundaries | Must self-discipline module boundaries; a bad import can violate them silently until enforced by lint rules (tracked for Phase 9) |
| Separate GPU worker service from day one | Worker scales on a different axis than the API | Slightly more deployment complexity even before it does anything (Phase 1-6) |
| Stateless JWT access tokens + revocable refresh tokens | Access tokens need no DB round-trip to verify (fast); refresh tokens support "log out everywhere" | A revoked access token remains valid until its own short expiry (15 min) — acceptable per the Blueprint's threat model, revisit if that changes |
| Clean Architecture (domain has zero framework imports) | Business rules are unit-testable without a database or HTTP server | More files/indirection per feature than a typical FastAPI CRUD app |
| SQLite for integration tests, Postgres in CI/prod | Fast local feedback loop | A small class of Postgres-specific behavior (e.g., certain constraint errors) is only caught in CI, not on a laptop |
