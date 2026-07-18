"""
Unit tests for src.infrastructure.security.jwt_service.
"""

import uuid

import pytest
from jose import jwt

from src.config.settings import get_settings
from src.domain.identity.exceptions import InvalidRefreshTokenError
from src.infrastructure.security.jwt_service import (
    TokenType,
    create_access_token,
    create_refresh_token,
    decode_token,
)


def test_access_token_round_trips():
    user_id = uuid.uuid4()

    token = create_access_token(user_id)
    payload = decode_token(token, expected_type=TokenType.ACCESS)

    assert payload.user_id == user_id
    assert payload.token_type == TokenType.ACCESS


def test_refresh_token_round_trips_and_returns_metadata():
    user_id = uuid.uuid4()

    token, jti, expires_at = create_refresh_token(user_id)
    payload = decode_token(token, expected_type=TokenType.REFRESH)

    assert payload.user_id == user_id
    assert payload.jti == jti
    assert payload.expires_at == expires_at


def test_decode_rejects_wrong_token_type():
    """An access token must not be usable where a refresh token is expected."""
    access_token = create_access_token(uuid.uuid4())

    with pytest.raises(InvalidRefreshTokenError):
        decode_token(access_token, expected_type=TokenType.REFRESH)


def test_decode_rejects_tampered_signature():
    token = create_access_token(uuid.uuid4())
    tampered = token[:-4] + "abcd"

    with pytest.raises(InvalidRefreshTokenError):
        decode_token(tampered, expected_type=TokenType.ACCESS)


def test_decode_rejects_expired_token():
    settings = get_settings()
    user_id = uuid.uuid4()

    from datetime import datetime, timedelta, timezone

    past = datetime.now(timezone.utc) - timedelta(minutes=5)
    expired_claims = {
        "sub": str(user_id),
        "jti": str(uuid.uuid4()),
        "type": TokenType.ACCESS.value,
        "iat": past - timedelta(minutes=1),
        "exp": past,
    }
    expired_token = jwt.encode(expired_claims, settings.secret_key, algorithm=settings.jwt_algorithm)

    with pytest.raises(InvalidRefreshTokenError):
        decode_token(expired_token, expected_type=TokenType.ACCESS)
