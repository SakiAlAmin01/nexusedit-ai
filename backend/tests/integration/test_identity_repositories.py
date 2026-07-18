"""
Integration tests: SQLAlchemy repositories against a real (in-memory) database.

Unlike the unit tests (which use in-memory fakes), these exercise actual SQL
generation, constraints, and the domain<->ORM mapping. SQLite is used here
for speed and zero external dependencies; the same tables are also created
by the CI workflow against real PostgreSQL to catch dialect-specific issues
before deploy.
"""

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.domain.identity.entities import RefreshToken, User
from src.domain.identity.value_objects import Email, Role
from src.infrastructure.db.base import Base
from src.infrastructure.db.repositories.refresh_token_repository import (
    SqlAlchemyRefreshTokenRepository,
)
from src.infrastructure.db.repositories.user_repository import SqlAlchemyUserRepository
from src.infrastructure.security.password_hasher import hash_password

# Import models so their tables register on Base.metadata before create_all.
from src.models import identity  # noqa: F401


@pytest.fixture
async def db_session():
    """Provides a fresh in-memory SQLite database for a single test."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    await engine.dispose()


async def test_user_repository_add_and_get_by_email(db_session):
    repo = SqlAlchemyUserRepository(db_session)
    user = User(
        email=Email("jane@example.com"),
        hashed_password=hash_password("a-strong-password"),
        full_name="Jane Doe",
    )

    await repo.add(user)
    await db_session.commit()

    fetched = await repo.get_by_email(Email("jane@example.com"))
    assert fetched is not None
    assert fetched.id == user.id
    assert fetched.full_name == "Jane Doe"
    assert fetched.role == Role.USER


async def test_user_repository_update_persists_changes(db_session):
    repo = SqlAlchemyUserRepository(db_session)
    user = User(
        email=Email("jane@example.com"),
        hashed_password=hash_password("a-strong-password"),
        full_name="Jane Doe",
    )
    await repo.add(user)
    await db_session.commit()

    user.full_name = "Jane Smith"
    user.mfa_enabled = True
    await repo.update(user)
    await db_session.commit()

    fetched = await repo.get_by_id(user.id)
    assert fetched.full_name == "Jane Smith"
    assert fetched.mfa_enabled is True


async def test_refresh_token_repository_revoke(db_session):
    from datetime import datetime, timedelta, timezone
    import uuid

    user_repo = SqlAlchemyUserRepository(db_session)
    user = User(
        email=Email("jane@example.com"),
        hashed_password=hash_password("a-strong-password"),
        full_name="Jane Doe",
    )
    await user_repo.add(user)
    await db_session.commit()

    token_repo = SqlAlchemyRefreshTokenRepository(db_session)
    token = RefreshToken(
        jti=uuid.uuid4(),
        user_id=user.id,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    await token_repo.add(token)
    await db_session.commit()

    assert (await token_repo.get_by_jti(token.jti)).is_active()

    await token_repo.revoke(token.jti)
    await db_session.commit()

    assert not (await token_repo.get_by_jti(token.jti)).is_active()


async def test_user_email_uniqueness_is_enforced(db_session):
    from sqlalchemy.exc import IntegrityError

    repo = SqlAlchemyUserRepository(db_session)
    await repo.add(
        User(email=Email("jane@example.com"), hashed_password="x", full_name="Jane")
    )
    await db_session.commit()

    await repo.add(
        User(email=Email("jane@example.com"), hashed_password="y", full_name="Jane 2")
    )
    with pytest.raises(IntegrityError):
        await db_session.commit()
