"""
In-memory fake repositories for fast, DB-free use-case unit tests.

These satisfy the same abstract interfaces the real SQLAlchemy repositories
do, so use cases under test are exercised through the exact same seam
they'll use in production — only the storage backend differs.
"""

import uuid

from src.domain.identity.entities import RefreshToken, User
from src.domain.identity.repositories import RefreshTokenRepository, UserRepository
from src.domain.identity.value_objects import Email


class FakeUserRepository(UserRepository):
    def __init__(self) -> None:
        self._by_id: dict[uuid.UUID, User] = {}

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return self._by_id.get(user_id)

    async def get_by_email(self, email: Email) -> User | None:
        for user in self._by_id.values():
            if user.email == email:
                return user
        return None

    async def add(self, user: User) -> None:
        self._by_id[user.id] = user

    async def update(self, user: User) -> None:
        self._by_id[user.id] = user


class FakeRefreshTokenRepository(RefreshTokenRepository):
    def __init__(self) -> None:
        self._by_jti: dict[uuid.UUID, RefreshToken] = {}

    async def add(self, token: RefreshToken) -> None:
        self._by_jti[token.jti] = token

    async def get_by_jti(self, jti: uuid.UUID) -> RefreshToken | None:
        return self._by_jti.get(jti)

    async def revoke(self, jti: uuid.UUID) -> None:
        token = self._by_jti.get(jti)
        if token is not None:
            from dataclasses import replace
            from datetime import datetime, timezone

            self._by_jti[jti] = replace(token, revoked_at=datetime.now(timezone.utc))

    async def revoke_all_for_user(self, user_id: uuid.UUID) -> None:
        for jti, token in list(self._by_jti.items()):
            if token.user_id == user_id:
                await self.revoke(jti)
