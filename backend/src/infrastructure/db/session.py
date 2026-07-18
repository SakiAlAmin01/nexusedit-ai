"""
Database engine and session management.

Provides the single async SQLAlchemy engine for the process and a FastAPI
dependency for obtaining a request-scoped session. Per Clean Architecture,
this is the *only* module aware of the concrete database driver/connection
string; domain and application code depend only on repository interfaces.
"""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from src.config.settings import get_settings

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    """Returns the process-wide async SQLAlchemy engine, creating it on first use.

    Returns:
        The configured AsyncEngine instance.
    """
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(
            settings.database_url,
            pool_size=settings.database_pool_size,
            max_overflow=settings.database_max_overflow,
            pool_pre_ping=True,
            echo=settings.debug,
        )
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Returns the process-wide async session factory, creating it on first use.

    Returns:
        The configured async_sessionmaker instance.
    """
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=get_engine(),
            expire_on_commit=False,
            autoflush=False,
        )
    return _session_factory


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding a request-scoped database session.

    The session is committed if the request handler completes without
    raising, and rolled back otherwise. Always closed at the end of the
    request regardless of outcome.

    Yields:
        An active AsyncSession bound to the request lifecycle.
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def check_database_connection() -> bool:
    """Verifies database connectivity by executing a trivial round-trip query.

    Used by the health-check endpoint and startup readiness probe.

    Returns:
        True if the database responded successfully, False otherwise.
    """
    from sqlalchemy import text

    try:
        engine = get_engine()
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
