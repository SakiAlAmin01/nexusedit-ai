# Contributing to NexusEdit AI

## Repository structure

See the root `README.md`'s "Architecture at a glance" section and
`docs/ARCHITECTURE.md` for the full picture. In short: `backend/` is a
FastAPI modular monolith organized by Clean Architecture layers within each
bounded context; `frontend/` is a Next.js App Router app organized by
feature module.

## Branching strategy

Trunk-based development with short-lived feature branches:

- `main` is always deployable. CI must pass before merge; no direct pushes.
- Feature branches: `feature/<short-description>` (e.g., `feature/mfa-enrollment`)
- Fix branches: `fix/<short-description>`
- Chore/infra branches: `chore/<short-description>`
- Branch from `main`, keep branches short-lived (days, not weeks) to minimize merge drift.

## Git commit conventions

[Conventional Commits](https://www.conventionalcommits.org/), enforced by
convention (not yet by a commit-lint hook — a reasonable Phase 9 addition):

```
<type>(<scope>): <short summary>

[optional body]

[optional footer(s)]
```

Types: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `perf`, `ci`, `build`.
Scope is the bounded context or area touched: `auth`, `images`, `billing`,
`frontend`, `ci`, `docs`, etc.

Examples:
```
feat(auth): add TOTP-based MFA enrollment
fix(auth): reject expired refresh tokens on rotation
docs(auth): document error codes in module README
test(auth): cover MFA-required login path
```

## Development workflow

1. Pick up or file an issue describing the change.
2. Branch from `main`.
3. Implement the change following the layering rules in
   `docs/ARCHITECTURE.md` — domain code must not import FastAPI/SQLAlchemy;
   route handlers must stay thin (parse → call a use case → map response).
4. Write tests alongside the code, not after: unit tests for new domain/
   application logic, integration tests for new repository behavior. See
   `TESTING.md` for the pyramid and coverage expectations.
5. Update the relevant module README if you added a new public API,
   changed a security-relevant behavior, or introduced a new error code.
6. Run the full local check before opening a PR:
   ```bash
   cd backend && ruff check . && mypy src && pytest --cov=src --cov-fail-under=80
   cd frontend && pnpm lint && pnpm typecheck && pnpm build
   ```
7. Open a PR against `main`.

## Pull request guidelines

- Keep PRs scoped to one logical change. A PR implementing a use case and
  one implementing its API route can be separate if that's easier to review.
- PR description should state: what changed, why, and how it was tested.
- Link the tracking issue.
- Update `CHANGELOG.md` under "Unreleased" for any user-facing or
  API-contract change.
- All CI checks (lint, type-check, tests, coverage gate, security scans)
  must pass before requesting review.

## Code review process

- At least one approval required before merge.
- Reviewers check: correctness, adherence to the layering rules, test
  coverage of new logic, and whether documentation was updated alongside
  the code (not treated as a follow-up).
- Author resolves conversations; reviewer re-approves after changes rather
  than assuming a "fixed" comment is sufficient.
- Prefer small, frequent PRs over large ones — easier to review thoroughly,
  easier to revert if something's wrong.

## Debugging

- Backend: `uvicorn main:app --reload` gives auto-reload + a full traceback
  in the terminal; `/docs` gives an interactive Swagger UI for manual
  endpoint testing without a frontend.
- Correlation IDs: every response carries an `X-Request-ID` header; grep
  backend logs for that ID to see every log line from that specific request.
- Frontend: React Query Devtools are not yet wired in (Phase 3+ once there's
  meaningful server state beyond the health check) — for now, the Network
  tab plus the `ApiStatusBadge` component's states are the fastest signal.

## Building the project

See the root `README.md`'s Quickstart section for Docker and non-Docker
build/run instructions.
