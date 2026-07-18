"""
Unit tests for src.application.identity.mfa.
"""

import pytest
import pyotp

from src.application.identity.dto import RegisterUserInput
from src.application.identity.mfa import ConfirmMfaUseCase, EnableMfaUseCase
from src.application.identity.register_user import RegisterUserUseCase
from src.domain.identity.exceptions import InvalidMfaCodeError, MfaAlreadyEnabledError
from tests.unit.identity.fakes import FakeUserRepository


async def _register(user_repo):
    result = await RegisterUserUseCase(user_repo).execute(
        RegisterUserInput(email="jane@example.com", password="a-strong-password", full_name="Jane")
    )
    return result.id


async def test_enable_mfa_generates_secret_without_activating_it():
    user_repo = FakeUserRepository()
    user_id = await _register(user_repo)

    setup = await EnableMfaUseCase(user_repo).execute(user_id)

    user = await user_repo.get_by_id(user_id)
    assert user.mfa_secret == setup.secret
    assert user.mfa_enabled is False
    assert setup.provisioning_uri.startswith("otpauth://totp/")


async def test_enable_mfa_rejects_when_already_enabled():
    user_repo = FakeUserRepository()
    user_id = await _register(user_repo)
    await EnableMfaUseCase(user_repo).execute(user_id)
    user = await user_repo.get_by_id(user_id)
    user.mfa_enabled = True
    await user_repo.update(user)

    with pytest.raises(MfaAlreadyEnabledError):
        await EnableMfaUseCase(user_repo).execute(user_id)


async def test_confirm_mfa_activates_account_with_correct_code():
    user_repo = FakeUserRepository()
    user_id = await _register(user_repo)
    setup = await EnableMfaUseCase(user_repo).execute(user_id)
    valid_code = pyotp.TOTP(setup.secret).now()

    await ConfirmMfaUseCase(user_repo).execute(user_id, valid_code)

    user = await user_repo.get_by_id(user_id)
    assert user.mfa_enabled is True


async def test_confirm_mfa_rejects_wrong_code():
    user_repo = FakeUserRepository()
    user_id = await _register(user_repo)
    await EnableMfaUseCase(user_repo).execute(user_id)

    with pytest.raises(InvalidMfaCodeError):
        await ConfirmMfaUseCase(user_repo).execute(user_id, "000000")

    user = await user_repo.get_by_id(user_id)
    assert user.mfa_enabled is False
