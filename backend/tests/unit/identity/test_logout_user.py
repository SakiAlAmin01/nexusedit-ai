"""
Unit tests for src.application.identity.logout_user.
"""

import pytest

from src.application.identity.dto import LoginInput, RegisterUserInput
from src.application.identity.login_user import LoginUseCase
from src.application.identity.logout_user import LogoutUseCase
from src.application.identity.refresh_token import RefreshTokenUseCase
from src.application.identity.register_user import RegisterUserUseCase
from src.domain.identity.exceptions import InvalidRefreshTokenError
from tests.unit.identity.fakes import FakeRefreshTokenRepository, FakeUserRepository


async def test_logout_revokes_the_refresh_token():
    user_repo = FakeUserRepository()
    token_repo = FakeRefreshTokenRepository()
    await RegisterUserUseCase(user_repo).execute(
        RegisterUserInput(email="jane@example.com", password="a-strong-password", full_name="Jane")
    )
    tokens = await LoginUseCase(user_repo, token_repo).execute(
        LoginInput(email="jane@example.com", password="a-strong-password")
    )

    await LogoutUseCase(token_repo).execute(tokens.refresh_token)

    with pytest.raises(InvalidRefreshTokenError):
        await RefreshTokenUseCase(user_repo, token_repo).execute(tokens.refresh_token)


async def test_logout_all_devices_revokes_every_session():
    from src.domain.identity.value_objects import Email

    user_repo = FakeUserRepository()
    token_repo = FakeRefreshTokenRepository()
    await RegisterUserUseCase(user_repo).execute(
        RegisterUserInput(email="jane@example.com", password="a-strong-password", full_name="Jane")
    )
    login_use_case = LoginUseCase(user_repo, token_repo)
    session_a = await login_use_case.execute(
        LoginInput(email="jane@example.com", password="a-strong-password")
    )
    session_b = await login_use_case.execute(
        LoginInput(email="jane@example.com", password="a-strong-password")
    )
    user = await user_repo.get_by_email(Email("jane@example.com"))

    await LogoutUseCase(token_repo).execute_all_devices(user.id)

    refresh_use_case = RefreshTokenUseCase(user_repo, token_repo)
    with pytest.raises(InvalidRefreshTokenError):
        await refresh_use_case.execute(session_a.refresh_token)
    with pytest.raises(InvalidRefreshTokenError):
        await refresh_use_case.execute(session_b.refresh_token)
