"""
Identity repository interfaces.

Per Dependency Inversion, the application layer depends on these
abstractions, never on `src/infrastructure/db/repositories` directly.
Concrete implementations (SQLAlchemy today; anything else tomorrow) are
injected at the API composition boundary.
"""

import uuid
from abc import ABC, abstractmethod

from src.domain.identity.entities import RefreshToken, User
from src.domain.identity.value_objects import Email


class UserRepository(ABC):
    """Persistence interface for `User` entities."""

    @abstractmethod
    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        """Fetches a user by ID.

        Args:
            user_id: The user's unique identifier.

        Returns:
            The matching User, or None if no such user exists.
        """
        raise NotImplementedError

    @abstractmethod
    async def get_by_email(self, email: Email) -> User | None:
        """Fetches a user by email address.

        Args:
            email: The email to look up.

        Returns:
            The matching User, or None if no such user exists.
        """
        raise NotImplementedError

    @abstractmethod
    async def add(self, user: User) -> None:
        """Persists a new user.

        Args:
            user: The user to persist. Must not already exist.
        """
        raise NotImplementedError

    @abstractmethod
    async def update(self, user: User) -> None:
        """Persists changes to an existing user.

        Args:
            user: The user with updated field values.
        """
        raise NotImplementedError


class RefreshTokenRepository(ABC):
    """Persistence interface for `RefreshToken` records."""

    @abstractmethod
    async def add(self, token: RefreshToken) -> None:
        """Persists a newly issued refresh token record.

        Args:
            token: The refresh token metadata to persist.
        """
        raise NotImplementedError

    @abstractmethod
    async def get_by_jti(self, jti: uuid.UUID) -> RefreshToken | None:
        """Fetches a refresh token record by its JWT ID.

        Args:
            jti: The token's unique JWT ID claim.

        Returns:
            The matching RefreshToken record, or None if not found.
        """
        raise NotImplementedError

    @abstractmethod
    async def revoke(self, jti: uuid.UUID) -> None:
        """Marks a single refresh token as revoked.

        Args:
            jti: The JWT ID of the token to revoke.
        """
        raise NotImplementedError

    @abstractmethod
    async def revoke_all_for_user(self, user_id: uuid.UUID) -> None:
        """Revokes every active refresh token belonging to a user.

        Used for "log out everywhere" and for forced session invalidation
        after a password change or suspected compromise.

        Args:
            user_id: The user whose tokens should all be revoked.
        """
        raise NotImplementedError
