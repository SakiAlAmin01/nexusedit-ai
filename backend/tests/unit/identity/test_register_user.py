"""
Unit tests for src.application.identity.register_user.

`asyncio_mode = "auto"` (see pyproject.toml) means async test functions run
automatically under pytest-asyncio -- no marker needed.
"""

import pytest

from src.application.identity.dto import RegisterUserInput
from src.application.identity.register_user import RegisterUserUseCase
from src.domain.identity.exceptions import EmailAlreadyRegisteredError
from src.infrastructure.security.password_hasher import verify_password
from tests.unit.identity.fakes import FakeUserRepository


async def test_register_creates_a_user_with_hashed_password():
    repo = FakeUserRepository()
    use_case = RegisterUserUseCase(repo)

    result = await use_case.execute(
        RegisterUserInput(email="jane@example.com", password="a-strong-password", full_name="Jane Doe")
    )

    assert result.email == "jane@example.com"
    assert result.full_name == "Jane Doe"
    assert result.role == "user"

    stored = await repo.get_by_id(result.id)
    assert stored is not None
    assert stored.hashed_password != "a-strong-password"
    assert verify_password("a-strong-password", stored.hashed_password)


async def test_register_rejects_duplicate_email():
    repo = FakeUserRepository()
    use_case = RegisterUserUseCase(repo)
    input_data = RegisterUserInput(email="jane@example.com", password="a-strong-password", full_name="Jane")

    await use_case.execute(input_data)

    with pytest.raises(EmailAlreadyRegisteredError):
        await use_case.execute(input_data)


async def test_register_rejects_invalid_email():
    repo = FakeUserRepository()
    use_case = RegisterUserUseCase(repo)

    with pytest.raises(ValueError):
        await use_case.execute(
            RegisterUserInput(email="not-an-email", password="a-strong-password", full_name="Jane")
        )
