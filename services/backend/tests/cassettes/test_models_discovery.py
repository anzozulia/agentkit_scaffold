"""Phase 8 TEST-05 L2 — schema-drift sentinel for OpenAI /v1/models response shape.

The backend lifespan calls /v1/models at startup to populate app.state.available_models.
If OpenAI changes the response shape (rename "id" → "model_id", drop "object" field, etc.)
the admin Agents page model dropdown breaks silently. This cassette catches that drift.

Re-record: as above (delete YAML + set key + run).
"""
from __future__ import annotations

import os
from pathlib import Path

import httpx
import pytest

CASSETTE_PATH = Path(__file__).parent / "cassettes" / "test_models_discovery_shape_unchanged.yaml"


def _skip_if_no_cassette_no_key():
    if not CASSETTE_PATH.exists() and not os.environ.get("OPENAI_API_KEY"):
        pytest.skip(
            "No cassette + no OPENAI_API_KEY — skipping. "
            "To record: export OPENAI_API_KEY and re-run."
        )


@pytest.mark.vcr
@pytest.mark.asyncio
async def test_models_discovery_shape_unchanged():
    """GET /v1/models response carries data: [{id, object, ...}, ...]."""
    _skip_if_no_cassette_no_key()
    api_key = os.environ.get("OPENAI_API_KEY", "REDACTED")  # cassette replay uses placeholder
    async with httpx.AsyncClient(base_url="https://api.openai.com", timeout=10.0) as client:
        resp = await client.get(
            "/v1/models",
            headers={"Authorization": f"Bearer {api_key}"},
        )
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body, f"Schema drift: expected 'data' key, got {list(body.keys())}"
    assert isinstance(body["data"], list)
    assert len(body["data"]) > 0
    first = body["data"][0]
    assert "id" in first, f"Schema drift: model entry missing 'id', got {list(first.keys())}"
    assert "object" in first, f"Schema drift: model entry missing 'object', got {list(first.keys())}"
