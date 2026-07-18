"""
Integration tests for the AI orchestrator diagnostics API.

Exercises the real FastAPI app (routing, dependency injection, response
envelopes) against the registry loaded from the actual
`config/ai_models.yaml`. Doesn't touch any adapter's `_load()`/`_run_inference()`
-- these endpoints only read metadata and routing decisions, never invoke
real inference.
"""

import pytest


async def test_list_models_returns_seeded_registry_entries(client):
    response = await client.get("/api/v1/ai/models")

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    model_ids = [m["model_id"] for m in body["data"]]
    assert "rmbg-2.0" in model_ids
    assert "sam2" in model_ids


async def test_list_models_filters_by_task_type(client):
    response = await client.get("/api/v1/ai/models", params={"task_type": "upscaling"})

    body = response.json()
    task_types = {m["task_type"] for m in body["data"]}
    assert task_types == {"upscaling"}


async def test_explain_routing_reports_direct_champion_for_a_task_with_no_special_strategy(client):
    response = await client.get("/api/v1/ai/route", params={"task_type": "background_removal"})

    assert response.status_code == 200
    body = response.json()
    assert body["data"]["routing"]["strategy"] == "direct_champion"
    assert body["data"]["routing"]["model"] == "rmbg-2.0@2.0.0"


async def test_explain_routing_rejects_invalid_task_type(client):
    response = await client.get("/api/v1/ai/route", params={"task_type": "not_a_real_task"})

    assert response.status_code == 422


@pytest.mark.parametrize("path", ["/api/v1/ai/models", "/api/v1/ai/route?task_type=segmentation"])
async def test_diagnostics_endpoints_do_not_require_authentication(client, path):
    """These are read-only operational visibility endpoints, not user data."""
    response = await client.get(path)
    assert response.status_code != 401


async def test_promote_requires_admin_role(client):
    response = await client.post(
        "/api/v1/ai/promote",
        json={"challenger_key": "does-not-matter@1.0", "champion_scores": [0.5], "challenger_scores": [0.9]},
    )

    # No Authorization header at all -> the bearer-auth dependency itself
    # rejects the request before the admin-role check ever runs.
    assert response.status_code == 403
