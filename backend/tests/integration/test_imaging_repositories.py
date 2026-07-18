"""
Integration tests: imaging SQLAlchemy repositories against an in-memory database.
"""

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.domain.identity.entities import User
from src.domain.identity.value_objects import Email
from src.domain.imaging.entities import Image, ProcessingJob
from src.domain.imaging.value_objects import ImageStatus, JobStatus
from src.infrastructure.db.base import Base
from src.infrastructure.db.repositories.image_repository import SqlAlchemyImageRepository
from src.infrastructure.db.repositories.processing_job_repository import (
    SqlAlchemyProcessingJobRepository,
)
from src.infrastructure.db.repositories.user_repository import SqlAlchemyUserRepository
from src.infrastructure.security.password_hasher import hash_password

# Import models so their tables register on Base.metadata before create_all.
from src.models import identity, imaging  # noqa: F401


@pytest.fixture
async def db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    await engine.dispose()


async def _create_owner(db_session):
    """Images have a real FK to users, so tests need an actual owner row."""
    user_repo = SqlAlchemyUserRepository(db_session)
    user = User(
        email=Email("jane@example.com"), hashed_password=hash_password("a-strong-password"), full_name="Jane"
    )
    await user_repo.add(user)
    await db_session.commit()
    return user.id


async def test_image_repository_add_and_get(db_session):
    owner_id = await _create_owner(db_session)
    repo = SqlAlchemyImageRepository(db_session)
    image = Image(
        owner_id=owner_id,
        original_filename="cat.png",
        content_type="image/png",
        size_bytes=1024,
        storage_key="uploads/a/b",
    )

    await repo.add(image)
    await db_session.commit()

    fetched = await repo.get_by_id(image.id)
    assert fetched is not None
    assert fetched.status == ImageStatus.PENDING_UPLOAD
    assert fetched.storage_key == "uploads/a/b"


async def test_image_repository_update_persists_status_change(db_session):
    owner_id = await _create_owner(db_session)
    repo = SqlAlchemyImageRepository(db_session)
    image = Image(
        owner_id=owner_id,
        original_filename="cat.png",
        content_type="image/png",
        size_bytes=1024,
        storage_key="uploads/a/b",
    )
    await repo.add(image)
    await db_session.commit()

    image.mark_uploaded()
    await repo.update(image)
    await db_session.commit()

    fetched = await repo.get_by_id(image.id)
    assert fetched.status == ImageStatus.UPLOADED


async def test_image_repository_list_for_owner_orders_newest_first(db_session):
    owner_id = await _create_owner(db_session)
    repo = SqlAlchemyImageRepository(db_session)

    import asyncio

    first = Image(
        owner_id=owner_id, original_filename="a.png", content_type="image/png", size_bytes=1, storage_key="k1"
    )
    await repo.add(first)
    await db_session.commit()
    await asyncio.sleep(0.01)

    second = Image(
        owner_id=owner_id, original_filename="b.png", content_type="image/png", size_bytes=1, storage_key="k2"
    )
    await repo.add(second)
    await db_session.commit()

    results = await repo.list_for_owner(owner_id)
    assert [r.id for r in results] == [second.id, first.id]


async def test_processing_job_repository_add_update_and_get_latest(db_session):
    owner_id = await _create_owner(db_session)
    image_repo = SqlAlchemyImageRepository(db_session)
    image = Image(
        owner_id=owner_id, original_filename="a.png", content_type="image/png", size_bytes=1, storage_key="k1"
    )
    await image_repo.add(image)
    await db_session.commit()

    job_repo = SqlAlchemyProcessingJobRepository(db_session)
    job = ProcessingJob(image_id=image.id, task_type="background_removal")
    await job_repo.add(job)
    await db_session.commit()

    fetched = await job_repo.get_latest_for_image(image.id)
    assert fetched.id == job.id
    assert fetched.status == JobStatus.PENDING

    job.mark_succeeded(model_used="rmbg-2.0@2.0.0", confidence=0.95, result_storage_key="results/a/b")
    await job_repo.update(job)
    await db_session.commit()

    updated = await job_repo.get_by_id(job.id)
    assert updated.status == JobStatus.SUCCEEDED
    assert updated.confidence == 0.95


async def test_image_storage_key_uniqueness_is_enforced(db_session):
    from sqlalchemy.exc import IntegrityError

    owner_id = await _create_owner(db_session)
    repo = SqlAlchemyImageRepository(db_session)
    await repo.add(
        Image(owner_id=owner_id, original_filename="a.png", content_type="image/png", size_bytes=1, storage_key="dup")
    )
    await db_session.commit()

    await repo.add(
        Image(owner_id=owner_id, original_filename="b.png", content_type="image/png", size_bytes=1, storage_key="dup")
    )
    with pytest.raises(IntegrityError):
        await db_session.commit()
