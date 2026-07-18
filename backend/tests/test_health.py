"""
Tests for the health-check endpoints.

`asyncio_mode = "auto"` (see pyproject.toml) means async test functions run
automatically under pytest-asyncio -- no `@pytest.mark.asyncio` needed.
"""


async def test_liveness_returns_200(client):
    """The liveness probe should always return 200 with no dependency checks."""
    response = await client.get("/api/v1/health/live")

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["status"] == "alive"


async def test_liveness_response_has_correlation_id_header(client):
    """Every response should echo a correlation ID header for request tracing."""
    response = await client.get("/api/v1/health/live")

    assert "X-Request-ID" in response.headers
