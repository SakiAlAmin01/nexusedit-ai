# Identity & Access

## Module Purpose

Owns account authentication and authorization: registration, login,
session management (JWT access/refresh tokens), multi-factor authentication
(TOTP), and role-based access control. Every other bounded context depends
on this module to know *who* is calling; this module depends on none of them.

## Responsibilities

- Register new accounts with securely hashed passwords.
- Authenticate credentials and issue short-lived access tokens + revocable refresh tokens.
- Enforce MFA (TOTP) for accounts that have enabled it.
- Support session revocation (single-device logout and "log out everywhere").
- Expose the current authenticated user and their role to every other route via dependency injection.
- Enforce role-based access control (`require_role`) for routes that need it.

**Explicitly not this module's responsibility:** organization/workspace
membership and team roles (Phase 6, Workspace & Collaboration) — this module
only knows a user's *global* platform role (user / org_admin / admin /
super_admin), not their role within a specific workspace. Developer API
keys for external/programmatic access belong to Phase 8 (Developer
Platform), not here, to avoid conflating "how a human logs into the app"
with "how a script authenticates to the API."

## Internal Architecture

Follows the project's Clean Architecture layering strictly:

```
domain/identity/          Framework-free entities, value objects, repository interfaces, exceptions
application/identity/     Use cases (one per business operation) — orchestrate domain + infrastructure
infrastructure/security/  Password hashing, JWT issuance/verification, TOTP
infrastructure/db/repositories/  SQLAlchemy implementations of the domain's repository interfaces
models/identity.py        SQLAlchemy ORM models (UserModel, RefreshTokenModel)
validators/identity_schemas.py  Pydantic request/response schemas (wire format)
api/v1/auth/              FastAPI router + dependencies (the only layer that knows about HTTP)
```

Data flows one direction: `api` → `application` (use case) → `domain`
(rules) + `infrastructure` (persistence/crypto). The domain layer never
imports FastAPI, Pydantic, or SQLAlchemy.

## Folder Structure

| Path | Contents |
|---|---|
| `src/domain/identity/entities.py` | `User`, `RefreshToken` dataclasses |
| `src/domain/identity/value_objects.py` | `Email`, `Role` |
| `src/domain/identity/repositories.py` | `UserRepository`, `RefreshTokenRepository` interfaces |
| `src/domain/identity/exceptions.py` | Domain-specific errors (e.g. `InvalidCredentialsError`) |
| `src/application/identity/*.py` | One file per use case (register, login, refresh, logout, mfa) |
| `src/infrastructure/security/*.py` | `password_hasher.py`, `jwt_service.py`, `totp_service.py` |
| `src/infrastructure/db/repositories/*.py` | SQLAlchemy repository implementations |
| `src/models/identity.py` | ORM models |
| `src/validators/identity_schemas.py` | Pydantic schemas |
| `src/api/v1/auth/router.py` | Route handlers |
| `src/api/v1/auth/dependencies.py` | `get_current_user`, `require_role`, repository injection |

## Dependencies

- **`passlib[bcrypt]`** — password hashing.
- **`python-jose[cryptography]`** — JWT signing/verification (HS256).
- **`pyotp`** — TOTP generation/verification for MFA.
- **`sqlalchemy` (async) + `asyncpg`** — persistence.
- Depends on the shared `src/config`, `src/exceptions`, `src/logging`, `src/utilities` cross-cutting modules. Depends on no other bounded context.

## Configuration

All via environment variables (see root `.env.example`):

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | HMAC signing key for JWTs. **Must** be a long random value in any non-local environment. |
| `JWT_ALGORITHM` | Signing algorithm (default `HS256`). |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | Access token lifetime (default 15). |
| `JWT_REFRESH_TOKEN_EXPIRE_MINUTES` | Refresh token lifetime (default 10080 = 7 days). |

## Public APIs

| Method | Path | Auth required | Purpose |
|---|---|---|---|
| POST | `/api/v1/auth/register` | No | Create an account |
| POST | `/api/v1/auth/login` | No | Authenticate, receive tokens |
| POST | `/api/v1/auth/refresh` | No (refresh token in body) | Rotate a token pair |
| POST | `/api/v1/auth/logout` | No (refresh token in body) | Revoke a session |
| GET | `/api/v1/auth/me` | Yes (access token) | Get the caller's profile |
| POST | `/api/v1/auth/mfa/enable` | Yes | Begin TOTP enrollment |
| POST | `/api/v1/auth/mfa/confirm` | Yes | Activate TOTP after verifying a code |

Full request/response schemas, status codes, and error bodies are
auto-generated at `/docs` (Swagger UI) and `/openapi.json` whenever the API
is running — that's the source of truth for wire format, not this file.

### Error codes this module can return

| Code | HTTP status | Meaning |
|---|---|---|
| `EMAIL_ALREADY_REGISTERED` | 409 | Registration with an email already in use |
| `INVALID_CREDENTIALS` | 401 | Wrong email/password (deliberately identical for both cases) |
| `ACCOUNT_INACTIVE` | 403 | Login attempt on a deactivated account |
| `MFA_REQUIRED` | 401 | Password correct, but account requires an MFA code not yet supplied |
| `INVALID_MFA_CODE` | 401 | Supplied TOTP code is wrong or expired |
| `MFA_ALREADY_ENABLED` | 409 | MFA enrollment attempted on an account that already has it |
| `INVALID_REFRESH_TOKEN` | 401 | Refresh token malformed, expired, revoked, or already rotated |

## Internal Workflow

1. **Registration**: validate email format (`Email` value object) → check
   uniqueness → hash password (bcrypt) → persist.
2. **Login**: look up by email → verify password hash → check `is_active` →
   if `mfa_enabled`, require and verify a TOTP code → issue access token
   (stateless JWT) + refresh token (JWT + DB record for revocation).
3. **Refresh**: verify JWT signature/expiry → look up the `jti` in
   `refresh_tokens` → confirm not revoked/expired → **revoke it and issue a
   new pair** (rotation) → persist the new record.
4. **Logout**: verify the refresh token → revoke its `jti`. The paired
   access token remains valid until its own (short) natural expiry — see
   Security Considerations.

## Security Considerations

- **Passwords** are bcrypt-hashed (`passlib`) and never logged; `needs_rehash`
  supports rolling forward to a stronger work factor without forcing resets.
- **Timing/enumeration**: login returns the identical `INVALID_CREDENTIALS`
  error whether the email doesn't exist or the password is wrong.
- **Refresh token rotation**: each refresh token is single-use. Reuse of an
  already-rotated token is a signal of possible token theft — currently just
  rejected; wiring this into an actual alert is a Phase 9 hardening item.
- **MFA secret storage**: `mfa_secret` is stored as plaintext in the
  database in Phase 2. This is acceptable for local development only.
  **Before production**, encrypt this column at rest (e.g., via a KMS-backed
  encryption layer or pgcrypto) — tracked as a Phase 9 requirement. Don't
  ship this module to production traffic without addressing it.
- **Access token revocation gap**: because access tokens are stateless, a
  logout or account deactivation does not invalidate access tokens already
  issued — they simply expire naturally within `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`
  (default 15 min). This is a deliberate trade-off (see `docs/ARCHITECTURE.md`);
  if your threat model requires immediate revocation, an access-token
  denylist in Redis would need to be added.
- **`SECRET_KEY`** must be a long, random, environment-specific secret in
  any deployed environment — the `.env.example` default is for local
  development only and must never be reused.

## Performance Considerations

- Login and refresh each perform one DB round-trip (`get_by_email`/`get_by_id`)
  plus one write; no N+1 patterns.
- Access token verification is pure computation (JWT signature check) — no
  DB or Redis round-trip, so it adds negligible latency to every
  authenticated request.
- bcrypt is deliberately slow (~100ms range depending on work factor) — this
  is a security feature, not a bug, but means login/register throughput is
  bounded by CPU, not I/O. If login volume ever becomes a bottleneck, scale
  API replicas horizontally rather than lowering the work factor.

## Common Errors & Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `401 INVALID_REFRESH_TOKEN` immediately after a successful login | Client attempted to reuse a refresh token that was already rotated by a prior `/refresh` call | Always use the *latest* refresh token returned; don't cache an old one |
| `403 ACCOUNT_INACTIVE` for a user who insists their account is fine | `is_active` was set to `False` (e.g., by an admin action, not yet implemented in Phase 2) | Check the `users.is_active` column directly until an admin API exists (Phase 8) |
| MFA confirm always fails | Clock drift between server and authenticator app beyond the 1-step (±30s) tolerance | Verify server time is NTP-synced; `verify_totp_code`'s `valid_window` can be widened if needed |
| `422` on register with a seemingly valid password | Password shorter than 10 characters (schema-level `min_length`) | Enforce the same minimum client-side to avoid a round-trip |

## Maintenance Guide

- Adding a new role: extend `Role` in `value_objects.py` and its `rank`
  mapping. Ranks must stay contiguous and ordered; a gap doesn't break
  anything but a wrong order silently changes who can access what — cover
  any new role in `tests/unit/identity/test_value_objects.py`.
- Rotating `SECRET_KEY` in production invalidates every outstanding access
  and refresh token immediately (all users logged out). Plan a maintenance
  window or implement dual-key verification (accept old + new key for a
  transition period) if that's unacceptable.
- Changing token lifetimes (`JWT_*_EXPIRE_MINUTES`) is a pure config change,
  no code or migration required.

## Future Extension Points

- **API keys for programmatic access** (Phase 8, Developer Platform) — will
  reuse `UserRepository` and RBAC but add a separate `ApiKeyRepository` and
  a distinct auth dependency (`get_current_user_or_api_key`) rather than
  overloading this module.
- **OAuth/social login** — would add new use cases (`LoginWithGoogleUseCase`,
  etc.) alongside `LoginUseCase`, converging on the same `AuthTokens` output,
  without touching existing password-based login.
- **Access-token denylist** for immediate revocation (Phase 9) — would add a
  Redis-backed check in `get_current_user`; deliberately not built now to
  avoid adding a Redis round-trip to every request before there's a
  concrete security requirement forcing that trade-off.
- **Encrypted MFA secrets at rest** (Phase 9) — see Security Considerations above.
