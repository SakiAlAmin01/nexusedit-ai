"""
Alembic migration environment.

Wires Alembic to the application's own Settings (so the DB URL is never
duplicated between `.env` and `alembic.ini`) and to the shared declarative
`Base.metadata` (so `alembic revision --autogenerate` can diff against every
model registered under `src/models/`).
"""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from src.config.settings import get_settings
from src.infrastructure.db.base import Base

# Import every model module here so it registers with Base.metadata before
# autogenerate runs.
from src.models import identity, imaging  # noqa: F401

config = context.config
settings = get_settings()
config.set_main_option("sqlalchemy.url", settings.database_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Runs migrations in 'offline' mode, emitting SQL without a live DB connection."""
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    """Runs the actual migration operations against a live connection.

    Args:
        connection: An active synchronous-style SQLAlchemy connection
            (provided via the async engine's run_sync bridge).
    """
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Runs migrations in 'online' mode against a live async database connection."""
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
