"""
SQLAlchemy-backed UserRepository implementation.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.identity.entities import User
from src.domain.identity.repositories import UserRepository
from src.domain.identity.value_objects import Email, Role
from src.models.identity import UserModel


def _to_entity(row: UserModel) -> User:
    """Maps a UserModel row to a domain User entity."""
    return User(
        id=row.id,
        email=Email(row.email),
        hashed_password=row.hashed_password,
        full_name=row.full_name,
        role=Role(row.role),
        is_active=row.is_active,
        is_email_verified=row.is_email_verified,
        mfa_enabled=row.mfa_enabled,
        mfa_secret=row.mfa_secret,
        created_at=row.created_at,
        last_login_at=row.last_login_at,
    )


def _to_row(user: User) -> UserModel:
    """Maps a domain User entity to a UserModel row."""
    return UserModel(
        id=user.id,
        email=str(user.email),
        hashed_password=user.hashed_password,
        full_name=user.full_name,
        role=user.role.value,
        is_active=user.is_active,
        is_email_verified=user.is_email_verified,
        mfa_enabled=user.mfa_enabled,
        mfa_secret=user.mfa_secret,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


class SqlAlchemyUserRepository(UserRepository):
    """Persists `User` entities via an async SQLAlchemy session.

    A new instance is created per request, scoped to that request's
    session, per the Unit of Work pattern used across the backend.
    """

    def __init__(self, session: AsyncSession) -> None:
        """Initializes the repository with a request-scoped session.

        Args:
            session: The active async SQLAlchemy session for this request.
        """
        self._session = session

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        row = await self._session.get(UserModel, user_id)
        return _to_entity(row) if row else None

    async def get_by_email(self, email: Email) -> User | None:
        result = await self._session.execute(
            select(UserModel).where(UserModel.email == str(email))
        )
        row = result.scalar_one_or_none()
        return _to_entity(row) if row else None

    async def add(self, user: User) -> None:
        self._session.add(_to_row(user))
        await self._session.flush()

    async def update(self, user: User) -> None:
        row = await self._session.get(UserModel, user.id)
        if row is None:
            raise ValueError(f"Cannot update non-existent user {user.id}")

        row.email = str(user.email)
        row.hashed_password = user.hashed_password
        row.full_name = user.full_name
        row.role = user.role.value
        row.is_active = user.is_active
        row.is_email_verified = user.is_email_verified
        row.mfa_enabled = user.mfa_enabled
        row.mfa_secret = user.mfa_secret
        row.last_login_at = user.last_login_at
        await self._session.flush()
