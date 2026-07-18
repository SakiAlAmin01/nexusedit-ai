"""
Shared pytest fixtures.
"""

import pytest
from httpx import ASGITransport, AsyncClient

from main import create_app


@pytest.fixture
def app():
    """Builds a fresh FastAPI app instance for a single test.

    Returns:
        A configured FastAPI application, isolated from other tests.
    """
    return create_app()


@pytest.fixture
async def client(app):
    """Provides an async HTTP client wired directly to the app (no network).

    Args:
        app: The FastAPI app fixture.

    Yields:
        An httpx.AsyncClient usable for making in-process requests.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
