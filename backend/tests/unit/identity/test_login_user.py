"""
Unit tests for src.application.identity.login_user.
"""

import pytest
import pyotp

from src.application.identity.dto import LoginInput, RegisterUserInput
from src.application.identity.login_user import LoginUseCase
from src.application.identity.register_user import RegisterUserUseCase
from src.domain.identity.exceptions import (
    AccountInactiveError,
    InvalidCredentialsError,
    InvalidMfaCodeError,
    MfaRequiredError,
)
from src.infrastructure.security.jwt_service import TokenType, decode_token
from tests.unit.identity.fakes import FakeRefreshTokenRepository, FakeUserRepository


async def _register(user_repo, email="jane@example.com", password="a-strong-password"):
    await RegisterUserUseCase(user_repo).execute(
        RegisterUserInput(email=email, password=password, full_name="Jane Doe")
    )


async def test_login_succeeds_with_correct_credentials():
    user_repo = FakeUserRepository()
    token_repo = FakeRefreshTokenRepository()
    await _register(user_repo)

    tokens = await LoginUseCase(user_repo, token_repo).execute(
        LoginInput(email="jane@example.com", password="a-strong-password")
    )

    access_payload = decode_token(tokens.access_token, expected_type=TokenType.ACCESS)
    refresh_payload = decode_token(tokens.refresh_token, expected_type=TokenType.REFRESH)
    assert access_payload.user_id == refresh_payload.user_id


async def test_login_rejects_wrong_password():
    user_repo = FakeUserRepository()
    token_repo = FakeRefreshTokenRepository()
    await _register(user_repo)

    with pytest.raises(InvalidCredentialsError):
        await LoginUseCase(user_repo, token_repo).execute(
            LoginInput(email="jane@example.com", password="wrong-password")
        )


async def test_login_rejects_unknown_email_with_same_error_as_wrong_password():
    """Prevents user enumeration: both failure modes look identical to the caller."""
    user_repo = FakeUserRepository()
    token_repo = FakeRefreshTokenRepository()

    with pytest.raises(InvalidCredentialsError):
        await LoginUseCase(user_repo, token_repo).execute(
            LoginInput(email="nobody@example.com", password="whatever")
        )


async def test_login_rejects_inactive_account():
    from src.domain.identity.value_objects import Email

    user_repo = FakeUserRepository()
    token_repo = FakeRefreshTokenRepository()
    await _register(user_repo)
    user = await user_repo.get_by_email(Email("jane@example.com"))
    user.is_active = False
    await user_repo.update(user)

    with pytest.raises(AccountInactiveError):
        await LoginUseCase(user_repo, token_repo).execute(
            LoginInput(email="jane@example.com", password="a-strong-password")
        )


async def test_login_requires_mfa_code_when_enabled():
    user_repo = FakeUserRepository()
    token_repo = FakeRefreshTokenRepository()
    await _register(user_repo)
    from src.domain.identity.value_objects import Email

    user = await user_repo.get_by_email(Email("jane@example.com"))
    user.mfa_enabled = True
    user.mfa_secret = pyotp.random_base32()
    await user_repo.update(user)

    with pytest.raises(MfaRequiredError):
        await LoginUseCase(user_repo, token_repo).execute(
            LoginInput(email="jane@example.com", password="a-strong-password")
        )


async def test_login_succeeds_with_valid_mfa_code():
    user_repo = FakeUserRepository()
    token_repo = FakeRefreshTokenRepository()
    await _register(user_repo)
    from src.domain.identity.value_objects import Email

    secret = pyotp.random_base32()
    user = await user_repo.get_by_email(Email("jane@example.com"))
    user.mfa_enabled = True
    user.mfa_secret = secret
    await user_repo.update(user)

    valid_code = pyotp.TOTP(secret).now()
    tokens = await LoginUseCase(user_repo, token_repo).execute(
        LoginInput(email="jane@example.com", password="a-strong-password", mfa_code=valid_code)
    )

    assert tokens.access_token


async def test_login_rejects_invalid_mfa_code():
    user_repo = FakeUserRepository()
    token_repo = FakeRefreshTokenRepository()
    await _register(user_repo)
    from src.domain.identity.value_objects import Email

    user = await user_repo.get_by_email(Email("jane@example.com"))
    user.mfa_enabled = True
    user.mfa_secret = pyotp.random_base32()
    await user_repo.update(user)

    with pytest.raises(InvalidMfaCodeError):
        await LoginUseCase(user_repo, token_repo).execute(
            LoginInput(email="jane@example.com", password="a-strong-password", mfa_code="000000")
        )
