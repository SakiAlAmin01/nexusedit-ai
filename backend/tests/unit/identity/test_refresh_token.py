"""
Unit tests for src.application.identity.refresh_token.
"""

import pytest

from src.application.identity.dto import LoginInput, RegisterUserInput
from src.application.identity.login_user import LoginUseCase
from src.application.identity.refresh_token import RefreshTokenUseCase
from src.application.identity.register_user import RegisterUserUseCase
from src.domain.identity.exceptions import InvalidRefreshTokenError
from tests.unit.identity.fakes import FakeRefreshTokenRepository, FakeUserRepository


async def _register_and_login(user_repo, token_repo):
    await RegisterUserUseCase(user_repo).execute(
        RegisterUserInput(email="jane@example.com", password="a-strong-password", full_name="Jane")
    )
    return await LoginUseCase(user_repo, token_repo).execute(
        LoginInput(email="jane@example.com", password="a-strong-password")
    )


async def test_refresh_issues_a_new_token_pair():
    user_repo = FakeUserRepository()
    token_repo = FakeRefreshTokenRepository()
    initial_tokens = await _register_and_login(user_repo, token_repo)

    new_tokens = await RefreshTokenUseCase(user_repo, token_repo).execute(
        initial_tokens.refresh_token
    )

    assert new_tokens.access_token != initial_tokens.access_token
    assert new_tokens.refresh_token != initial_tokens.refresh_token


async def test_refresh_token_cannot_be_reused_after_rotation():
    user_repo = FakeUserRepository()
    token_repo = FakeRefreshTokenRepository()
    initial_tokens = await _register_and_login(user_repo, token_repo)
    use_case = RefreshTokenUseCase(user_repo, token_repo)

    await use_case.execute(initial_tokens.refresh_token)

    with pytest.raises(InvalidRefreshTokenError):
        await use_case.execute(initial_tokens.refresh_token)


async def test_refresh_rejects_unknown_token():
    user_repo = FakeUserRepository()
    token_repo = FakeRefreshTokenRepository()
    from src.infrastructure.security.jwt_service import create_refresh_token
    import uuid

    unknown_token, _, _ = create_refresh_token(uuid.uuid4())

    with pytest.raises(InvalidRefreshTokenError):
        await RefreshTokenUseCase(user_repo, token_repo).execute(unknown_token)
