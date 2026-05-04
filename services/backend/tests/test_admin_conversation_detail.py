"""Integration tests for GET /api/admin/conversations/{id} — Phase 6 Plan 06-03 contract.

Covers:
- Full detail shape (REST-02 / D-40): conversation + turns + chatkit_items
- tool_calls embedded under each turn (D-40 — NOT tool_calls_by_turn map)
- Turns sorted by started_at asc; tool_calls within a turn sorted by started_at asc
- 404 on unknown conv_id
- args/result alias mapping for tool_call detail
"""
from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient

from app.persistence.models.chatkit_item import ChatKitItem
from app.persistence.models.conversation import Conversation
from app.persistence.models.tool_call import ToolCall
from app.persistence.models.turn import Turn


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_full_detail_shape(
    client: AsyncClient,
    valid_admin_jwt: str,
    seed_turns_and_tool_calls: tuple[Conversation, list[Turn], list[ToolCall]],
    seed_chatkit_items: list[ChatKitItem],
) -> None:
    """D-40: response has 3 top-level keys: conversation, turns, chatkit_items."""
    conv, _, _ = seed_turns_and_tool_calls
    resp = await client.get(
        f"/api/admin/conversations/{conv.id}", headers=_bearer(valid_admin_jwt)
    )
    assert resp.status_code == 200, f"unexpected: {resp.status_code} body={resp.text}"
    body = resp.json()
    assert set(body.keys()) == {"conversation", "turns", "chatkit_items"}
    assert body["conversation"]["id"] == str(conv.id)
    assert body["conversation"]["user_name"] == "Test User"
    assert body["conversation"]["status"] == "active"
    assert body["conversation"]["total_turns"] == 2
    assert body["conversation"]["total_tool_calls"] == 1
    assert set(body["conversation"]["agents_involved"]) == {
        "TriageAgent",
        "OrderLookupAgent",
    }
    assert len(body["turns"]) == 2
    assert len(body["chatkit_items"]) == 2


@pytest.mark.asyncio
async def test_tool_calls_embedded_under_turns(
    client: AsyncClient,
    valid_admin_jwt: str,
    seed_turns_and_tool_calls: tuple[Conversation, list[Turn], list[ToolCall]],
) -> None:
    """D-40: each turn carries embedded tool_calls list (NOT tool_calls_by_turn map)."""
    conv, _, _ = seed_turns_and_tool_calls
    resp = await client.get(
        f"/api/admin/conversations/{conv.id}", headers=_bearer(valid_admin_jwt)
    )
    assert resp.status_code == 200
    body = resp.json()
    # No top-level tool_calls_by_turn key.
    assert "tool_calls_by_turn" not in body
    # Each turn has a tool_calls list (possibly empty).
    for t in body["turns"]:
        assert "tool_calls" in t
        assert isinstance(t["tool_calls"], list)
    # The OrderLookupAgent turn should have 1 tool_call.
    order_turns = [t for t in body["turns"] if t["agent_name"] == "OrderLookupAgent"]
    assert len(order_turns) == 1
    assert len(order_turns[0]["tool_calls"]) == 1
    tc = order_turns[0]["tool_calls"][0]
    assert tc["tool_name"] == "get_order_status"
    # Wire shape uses 'args'/'result' (NOT 'arguments_json'/'result_json'):
    assert "args" in tc
    assert "result" in tc
    assert tc["args"] == {"order_id": "abc"}
    assert tc["result"] == {"status": "shipped"}


@pytest.mark.asyncio
async def test_turn_ordering(
    client: AsyncClient,
    valid_admin_jwt: str,
    seed_turns_and_tool_calls: tuple[Conversation, list[Turn], list[ToolCall]],
) -> None:
    """D-40: turns sorted by started_at asc."""
    conv, [turn1, turn2], _ = seed_turns_and_tool_calls
    resp = await client.get(
        f"/api/admin/conversations/{conv.id}", headers=_bearer(valid_admin_jwt)
    )
    body = resp.json()
    assert body["turns"][0]["id"] == str(turn1.id)  # TriageAgent (started earlier)
    assert body["turns"][1]["id"] == str(turn2.id)  # OrderLookupAgent


@pytest.mark.asyncio
async def test_unknown_id_returns_404(
    client: AsyncClient, valid_admin_jwt: str
) -> None:
    """REST-02: unknown conv_id returns 404."""
    fake_id = uuid.uuid4()
    resp = await client.get(
        f"/api/admin/conversations/{fake_id}", headers=_bearer(valid_admin_jwt)
    )
    assert resp.status_code == 404
    assert resp.json() == {"detail": "conversation not found"}


@pytest.mark.asyncio
async def test_invalid_uuid_returns_422(
    client: AsyncClient, valid_admin_jwt: str
) -> None:
    """Path parsing: non-UUID conv_id returns 422 (FastAPI built-in)."""
    resp = await client.get(
        "/api/admin/conversations/not-a-uuid", headers=_bearer(valid_admin_jwt)
    )
    assert resp.status_code == 422
