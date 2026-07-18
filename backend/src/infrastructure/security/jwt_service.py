"""
JWT service.

Issues and verifies signed JSON Web Tokens for both short-lived access
tokens and longer-lived refresh tokens. Access tokens are stateless
(verified by signature alone); refresh tokens are additionally checked
against `RefreshTokenRepository` so they can be individually revoked (see
`src/domain/identity/repositories.py`).
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum

from jose import JWTError, jwt

from src.config.settings import get_settings
from src.domain.identity.exceptions import InvalidRefreshTokenError


class TokenType(str, Enum):
    """Distinguishes access from refresh tokens via the `type` claim.

    Without this, a stolen access token could be replayed against the
    refresh endpoint (or vice versa) — the verifier below rejects any token
    whose `type` claim doesn't match what the caller expects.
    """

    ACCESS = "access"
    REFRESH = "refresh"


@dataclass(frozen=True, slots=True)
class TokenPayload:
    """Decoded, verified claims from a JWT.

    Attributes:
        user_id: The subject (`sub` claim) — the authenticated user's ID.
        jti: The token's unique ID claim.
        token_type: Whether this is an access or refresh token.
        expires_at: The token's expiry time (UTC).
    """

    user_id: uuid.UUID
    jti: uuid.UUID
    token_type: TokenType
    expires_at: datetime


def create_access_token(user_id: uuid.UUID) -> str:
    """Issues a short-lived access token for an authenticated user.

    Args:
        user_id: The authenticated user's ID.

    Returns:
        A signed JWT string.
    """
    settings = get_settings()
    expires_delta = timedelta(minutes=settings.jwt_access_token_expire_minutes)
    return _encode(user_id, TokenType.ACCESS, expires_delta)


def create_refresh_token(user_id: uuid.UUID) -> tuple[str, uuid.UUID, datetime]:
    """Issues a long-lived refresh token for an authenticated user.

    Args:
        user_id: The authenticated user's ID.

    Returns:
        A tuple of (signed JWT string, the token's jti, its expiry time) —
        the caller persists the jti/expiry via `RefreshTokenRepository` so
        the token can later be revoked.
    """
    settings = get_settings()
    expires_delta = timedelta(minutes=settings.jwt_refresh_token_expire_minutes)
    token, jti, expires_at = _encode_with_metadata(user_id, TokenType.REFRESH, expires_delta)
    return token, jti, expires_at


def decode_token(token: str, *, expected_type: TokenType) -> TokenPayload:
    """Verifies a JWT's signature and expiry, and checks its declared type.

    Args:
        token: The JWT string to verify.
        expected_type: The token type the caller expects (access or refresh).
            Prevents an access token from being replayed as a refresh token.

    Returns:
        The decoded, verified token payload.

    Raises:
        InvalidRefreshTokenError: If the token is malformed, expired, or of
            the wrong type. Named for the refresh flow since that's the only
            place decode failures currently surface as an API error; access
            token verification failures are handled by the caller.
    """
    settings = get_settings()
    try:
        claims = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise InvalidRefreshTokenError() from exc

    if claims.get("type") != expected_type.value:
        raise InvalidRefreshTokenError()

    try:
        return TokenPayload(
            user_id=uuid.UUID(claims["sub"]),
            jti=uuid.UUID(claims["jti"]),
            token_type=TokenType(claims["type"]),
            expires_at=datetime.fromtimestamp(claims["exp"], tz=timezone.utc),
        )
    except (KeyError, ValueError) as exc:
        raise InvalidRefreshTokenError() from exc


def _encode(user_id: uuid.UUID, token_type: TokenType, expires_delta: timedelta) -> str:
    """Encodes a JWT without returning its metadata separately (access tokens)."""
    token, _, _ = _encode_with_metadata(user_id, token_type, expires_delta)
    return token


def _encode_with_metadata(
    user_id: uuid.UUID, token_type: TokenType, expires_delta: timedelta
) -> tuple[str, uuid.UUID, datetime]:
    """Encodes a JWT and returns it alongside its jti and expiry.

    Args:
        user_id: The subject of the token.
        token_type: Whether this is an access or refresh token.
        expires_delta: How long until this token expires.

    Returns:
        A tuple of (signed JWT string, jti, expiry timestamp).
    """
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + expires_delta
    jti = uuid.uuid4()

    claims = {
        "sub": str(user_id),
        "jti": str(jti),
        "type": token_type.value,
        "iat": now,
        "exp": expires_at,
    }
    token = jwt.encode(claims, settings.secret_key, algorithm=settings.jwt_algorithm)
    return token, jti, expires_at
