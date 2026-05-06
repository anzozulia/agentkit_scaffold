"""Integration tests for /api/admin/agents/* — Phase 6 Plan 06-04 contract.

Covers:
- GET /agents returns the 4 seeded rows (D-43)
- role field is derived (D-43)
- GET /agents/models returns app.state.available_models (D-44)
- PATCH validates model against app.state.available_models (D-42)
- PATCH validates extra='forbid' (D-42)
- PATCH validates empty body (at least one of model/instructions required)
- PATCH success writes updated_at + updated_by_admin_id and returns full row
- 401 inheritance check is covered by Plan 06-06's test_admin_no_unauth.py.
"""
from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.persistence.models.agent_config import AgentConfig


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _seed_four_agents(session: AsyncSession) -> list[AgentConfig]:
    """Mirror Phase 5 D-22 seed shape — the 4 canonical rows."""
    rows = [
        AgentConfig(
            key="triage",
            display_name="Triage",
            model="gpt-5.4",
            instructions="You are a triage agent.",
            updated_at=datetime(2026, 5, 1, 10, 0, 0, tzinfo=UTC),
        ),
        AgentConfig(
            key="order",
            display_name="Order Lookup",
            model="gpt-5.4-mini",
            instructions="You look up orders.",
            updated_at=datetime(2026, 5, 1, 10, 0, 0, tzinfo=UTC),
        ),
        AgentConfig(
            key="catalog",
            display_name="Catalog",
            model="gpt-5.4-mini",
            instructions="You answer catalog questions.",
            updated_at=datetime(2026, 5, 1, 10, 0, 0, tzinfo=UTC),
        ),
        AgentConfig(
            key="returns",
            display_name="Returns",
            model="gpt-5.4-mini",
            instructions="You handle returns and cancellations.",
            updated_at=datetime(2026, 5, 1, 10, 0, 0, tzinfo=UTC),
        ),
    ]
    session.add_all(rows)
    await session.commit()
    return rows


@pytest.mark.asyncio
async def test_list_returns_four(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """REST-03: GET /agents returns 4 rows for the canonical seed."""
    await _seed_four_agents(session)
    resp = await client.get("/api/admin/agents", headers=_bearer(valid_admin_jwt))
    assert resp.status_code == 200, f"unexpected: {resp.status_code} body={resp.text}"
    body = resp.json()
    assert isinstance(body, list)
    assert len(body) == 4
    keys = {row["key"] for row in body}
    assert keys == {"triage", "order", "catalog", "returns"}


@pytest.mark.asyncio
async def test_list_returns_empty_when_unseeded(
    client: AsyncClient, valid_admin_jwt: str
) -> None:
    """GET /agents returns [] before make seed-agents — graceful fallback (NOT 500)."""
    resp = await client.get("/api/admin/agents", headers=_bearer(valid_admin_jwt))
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_role_is_derived(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """D-43: role is derived server-side from key.

    Example mappings: triage → 'Triage', order → 'Order Lookup'.
    """
    await _seed_four_agents(session)
    resp = await client.get("/api/admin/agents", headers=_bearer(valid_admin_jwt))
    body = resp.json()
    by_key = {row["key"]: row for row in body}
    assert by_key["triage"]["role"] == "Triage"
    assert by_key["order"]["role"] == "Order Lookup"
    assert by_key["catalog"]["role"] == "Catalog"
    assert by_key["returns"]["role"] == "Returns"


@pytest.mark.asyncio
async def test_models_endpoint(
    client: AsyncClient, valid_admin_jwt: str
) -> None:
    """D-44: GET /agents/models returns app.state.available_models passthrough."""
    resp = await client.get(
        "/api/admin/agents/models", headers=_bearer(valid_admin_jwt)
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "available_models" in body
    assert isinstance(body["available_models"], list)
    # conftest.py client fixture sets ["gpt-5.4", "gpt-5.4-mini"].
    assert "gpt-5.4" in body["available_models"]


@pytest.mark.asyncio
async def test_patch_updates_and_returns(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """REST-04: PATCH writes new model + instructions and returns full updated row."""
    await _seed_four_agents(session)
    resp = await client.patch(
        "/api/admin/agents/triage",
        json={"model": "gpt-5.4-mini", "instructions": "Updated triage instructions."},
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 200, f"unexpected: {resp.status_code} body={resp.text}"
    body = resp.json()
    assert body["key"] == "triage"
    assert body["model"] == "gpt-5.4-mini"
    assert body["instructions"] == "Updated triage instructions."
    assert body["role"] == "Triage"
    assert body["updated_by_admin_id"] is not None


@pytest.mark.asyncio
async def test_patch_rejects_unknown_model(
    client: AsyncClient,
    session: AsyncSession,
    valid_admin_jwt: str,
) -> None:
    """D-42: model not in app.state.available_models → 422 with loc=['body','model']."""
    await _seed_four_agents(session)
    # Override available_models to a known-narrow list; gpt-99 will not be in it.
    from app.main import app as fastapi_app
    fastapi_app.state.available_models = ["gpt-5.4"]
    try:
        resp = await client.patch(
            "/api/admin/agents/triage",
            json={"model": "gpt-99-nonexistent"},
            headers=_bearer(valid_admin_jwt),
        )
        assert resp.status_code == 422, f"unexpected: {resp.status_code} body={resp.text}"
        body = resp.json()
        # FastAPI exception_handler shape: {"detail": [...]}
        assert "detail" in body
        assert isinstance(body["detail"], list)
        assert len(body["detail"]) == 1
        assert body["detail"][0]["loc"] == ["body", "model"]
        assert body["detail"][0]["msg"] == "model not in available_models"
        assert body["detail"][0]["type"] == "value_error.model_not_available"
    finally:
        # Restore conftest fixture default to avoid cross-test contamination.
        fastapi_app.state.available_models = ["gpt-5.4", "gpt-5.4-mini"]


@pytest.mark.asyncio
async def test_patch_empty_body_rejected(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """D-42: empty body → 422 (at least one of model/instructions required)."""
    await _seed_four_agents(session)
    resp = await client.patch(
        "/api/admin/agents/triage",
        json={},
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 422
    body = resp.json()
    assert body["detail"][0]["type"] == "value_error.missing_update_field"


@pytest.mark.asyncio
async def test_patch_extra_field_rejected(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """D-42: extra fields beyond {model, instructions} → 422 (extra='forbid')."""
    await _seed_four_agents(session)
    resp = await client.patch(
        "/api/admin/agents/triage",
        json={"model": "gpt-5.4", "display_name": "Hijacked"},
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_patch_empty_instructions_rejected(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """instructions must be a non-empty string."""
    await _seed_four_agents(session)
    resp = await client.patch(
        "/api/admin/agents/triage",
        json={"instructions": "   "},
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 422
    body = resp.json()
    assert body["detail"][0]["type"] == "value_error.empty_instructions"


@pytest.mark.asyncio
async def test_patch_writes_updated_at_and_admin_id(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """D-42: updated_at is bumped + updated_by_admin_id is set to current admin's id."""
    rows = await _seed_four_agents(session)
    triage_row = next(r for r in rows if r.key == "triage")
    initial_updated_at = triage_row.updated_at
    resp = await client.patch(
        "/api/admin/agents/triage",
        json={"instructions": "Newer instructions."},
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 200
    body = resp.json()
    new_updated_at = datetime.fromisoformat(body["updated_at"].replace("Z", "+00:00"))
    assert new_updated_at > initial_updated_at
    assert body["updated_by_admin_id"] is not None


@pytest.mark.asyncio
async def test_patch_unknown_key_returns_404(
    client: AsyncClient, valid_admin_jwt: str
) -> None:
    """PATCH /agents/<unseeded-key> returns 404."""
    resp = await client.patch(
        "/api/admin/agents/nonexistent-key",
        json={"model": "gpt-5.4"},
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_by_key_returns_single_row(
    client: AsyncClient,
    session: AsyncSession,
    valid_admin_jwt: str,
) -> None:
    """REST-03 GET-by-key (Phase 7.2 item 18): returns single AgentConfigResponse for valid key.

    Plan-spec drift guard (Phase 7.1 carry-over): seeds the actual `agent_configs` row via
    `_seed_four_agents` helper — does NOT stub `AgentRepo.get_by_key`.
    """
    await _seed_four_agents(session)
    resp = await client.get(
        "/api/admin/agents/triage", headers=_bearer(valid_admin_jwt)
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["key"] == "triage"
    assert body["display_name"] == "Triage"
    assert body["role"] == "Triage"
    assert "model" in body
    assert "instructions" in body
    assert "updated_at" in body
    assert "updated_by_admin_id" in body


@pytest.mark.asyncio
async def test_get_by_key_404_when_unknown(
    client: AsyncClient,
    session: AsyncSession,
    valid_admin_jwt: str,
) -> None:
    """Phase 7.2 item 18: unknown key returns 404 (mirrors PATCH /{key} 404 shape)."""
    await _seed_four_agents(session)
    resp = await client.get(
        "/api/admin/agents/unknown", headers=_bearer(valid_admin_jwt)
    )
    assert resp.status_code == 404
    body = resp.json()
    assert "unknown" in body["detail"]


@pytest.mark.asyncio
async def test_get_by_key_401_when_unauth(
    client: AsyncClient,
    session: AsyncSession,
) -> None:
    """Phase 7.2 item 18: missing JWT returns 401 (auth inherited from authenticated_router)."""
    await _seed_four_agents(session)
    resp = await client.get("/api/admin/agents/triage")
    assert resp.status_code == 401
