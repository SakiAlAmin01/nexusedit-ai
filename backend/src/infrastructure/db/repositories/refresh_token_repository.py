"""
SQLAlchemy-backed RefreshTokenRepository implementation.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.identity.entities import RefreshToken
from src.domain.identity.repositories import RefreshTokenRepository
from src.models.identity import RefreshTokenModel


def _to_entity(row: RefreshTokenModel) -> RefreshToken:
    """Maps a RefreshTokenModel row to a domain RefreshToken entity."""
    return RefreshToken(
        jti=row.jti,
        user_id=row.user_id,
        expires_at=row.expires_at,
        created_at=row.created_at,
        revoked_at=row.revoked_at,
    )


class SqlAlchemyRefreshTokenRepository(RefreshTokenRepository):
    """Persists `RefreshToken` records via an async SQLAlchemy session."""

    def __init__(self, session: AsyncSession) -> None:
        """Initializes the repository with a request-scoped session.

        Args:
            session: The active async SQLAlchemy session for this request.
        """
        self._session = session

    async def add(self, token: RefreshToken) -> None:
        row = RefreshTokenModel(
            jti=token.jti,
            user_id=token.user_id,
            expires_at=token.expires_at,
            created_at=token.created_at,
            revoked_at=token.revoked_at,
        )
        self._session.add(row)
        await self._session.flush()

    async def get_by_jti(self, jti: uuid.UUID) -> RefreshToken | None:
        row = await self._session.get(RefreshTokenModel, jti)
        return _to_entity(row) if row else None

    async def revoke(self, jti: uuid.UUID) -> None:
        await self._session.execute(
            update(RefreshTokenModel)
            .where(RefreshTokenModel.jti == jti)
            .values(revoked_at=datetime.now(timezone.utc))
        )
        await self._session.flush()

    async def revoke_all_for_user(self, user_id: uuid.UUID) -> None:
        await self._session.execute(
            update(RefreshTokenModel)
            .where(RefreshTokenModel.user_id == user_id, RefreshTokenModel.revoked_at.is_(None))
            .values(revoked_at=datetime.now(timezone.utc))
        )
        await self._session.flush()
