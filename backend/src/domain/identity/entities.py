"""
Identity domain entities.

These are plain dataclasses, not SQLAlchemy models — the domain layer must
not depend on the persistence framework. `src/infrastructure/db/repositories`
translates between these entities and ORM rows.
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from src.domain.identity.value_objects import Email, Role


@dataclass(slots=True)
class User:
    """A registered account holder.

    Attributes:
        id: Unique identifier.
        email: The user's validated, unique email address.
        hashed_password: Bcrypt hash of the user's password. Never the
            plaintext password — that never leaves the request boundary.
        full_name: Display name.
        role: The user's RBAC role.
        is_active: Whether the account can currently authenticate. Set to
            False to suspend an account without deleting data.
        is_email_verified: Whether the user has confirmed ownership of `email`.
        mfa_enabled: Whether TOTP-based MFA is required at login.
        mfa_secret: Base32 TOTP secret, set once MFA setup is confirmed.
            Must be encrypted at rest in production (see module README's
            Security Considerations) — Phase 2 stores it as-is for local
            development; a KMS-backed encryption layer is a pre-production
            hardening item tracked for Phase 9.
        created_at: Account creation timestamp (UTC).
        last_login_at: Timestamp of the most recent successful login (UTC).
    """

    email: Email
    hashed_password: str
    full_name: str
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    role: Role = Role.USER
    is_active: bool = True
    is_email_verified: bool = False
    mfa_enabled: bool = False
    mfa_secret: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_login_at: datetime | None = None

    def can_authenticate(self) -> bool:
        """Returns whether this user is currently permitted to log in."""
        return self.is_active


@dataclass(slots=True)
class RefreshToken:
    """A record of an issued refresh token, enabling server-side revocation.

    We do not store the token itself (it's a bearer secret) — only its JWT ID
    (`jti`) and metadata, so a leaked token can be individually revoked
    without invalidating a user's other active sessions.

    Attributes:
        jti: The token's unique JWT ID claim.
        user_id: The user this token was issued to.
        expires_at: When this token naturally expires (UTC).
        created_at: When this token was issued (UTC).
        revoked_at: When this token was explicitly revoked, if ever.
    """

    jti: uuid.UUID
    user_id: uuid.UUID
    expires_at: datetime
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    revoked_at: datetime | None = None

    def is_active(self) -> bool:
        """Returns whether this token is still valid (not revoked, not expired)."""
        now = datetime.now(timezone.utc)
        return self.revoked_at is None and self.expires_at > now
