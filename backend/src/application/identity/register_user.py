"""
Use case: register a new user account.
"""

from src.application.identity.dto import RegisterUserInput, UserOutput
from src.domain.identity.entities import User
from src.domain.identity.exceptions import EmailAlreadyRegisteredError
from src.domain.identity.repositories import UserRepository
from src.domain.identity.value_objects import Email
from src.infrastructure.security.password_hasher import hash_password


class RegisterUserUseCase:
    """Creates a new user account with a securely hashed password."""

    def __init__(self, user_repository: UserRepository) -> None:
        """Initializes the use case.

        Args:
            user_repository: Repository for reading/writing User entities.
        """
        self._user_repository = user_repository

    async def execute(self, data: RegisterUserInput) -> UserOutput:
        """Registers a new user, rejecting duplicate emails.

        Args:
            data: The registration request data.

        Returns:
            The newly created user, as a UserOutput DTO.

        Raises:
            EmailAlreadyRegisteredError: If an account with this email already exists.
            ValueError: If the email is not a valid address (raised by `Email`).
        """
        email = Email(data.email)

        existing = await self._user_repository.get_by_email(email)
        if existing is not None:
            raise EmailAlreadyRegisteredError()

        user = User(
            email=email,
            hashed_password=hash_password(data.password),
            full_name=data.full_name.strip(),
        )
        await self._user_repository.add(user)

        return UserOutput(
            id=user.id,
            email=str(user.email),
            full_name=user.full_name,
            role=user.role.value,
            is_email_verified=user.is_email_verified,
            mfa_enabled=user.mfa_enabled,
        )
