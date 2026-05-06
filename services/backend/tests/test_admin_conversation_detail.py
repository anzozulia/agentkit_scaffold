"""Integration tests for GET /api/admin/conversations/{id} — Phase 6 Plan 06-03 contract.

Covers:
- Full detail shape (REST-02 / D-40): conversation + turns + chatkit_items
- tool_calls embedded under each turn (D-40 — NOT tool_calls_by_turn map)
- Turns sorted by started_at asc; tool_calls within a turn sorted by started_at asc
- 404 on unknown conv_id
- args/result alias mapping for tool_call detail
- Phase 7.1 Gap 6 regression: ChatKit ``data.type`` → role mapping survives the
  admin REST contract.
- Phase 7.2 item 21 (D-01 / D-02): idle threshold lazy ended_at write fires on
  the detail path (the WS snapshot frame ALSO reuses get_full_detail).
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.persistence.models.chatkit_item import ChatKitItem
from app.persistence.models.chatkit_thread import ChatKitThread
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


# ============================================================================
# Phase 7.3 Plan 05 — admin Conversation Detail surfaces customer_id +
# is_new_customer on the ConversationSummary payload (D-16 / D-17 / D-18).
# ============================================================================


@pytest.mark.asyncio
async def test_get_full_detail_includes_customer_id_and_is_new_customer(
    client: AsyncClient,
    valid_admin_jwt: str,
    seed_conversation: Conversation,
) -> None:
    """Phase 7.3 D-16 / D-17 / D-18: detail endpoint surfaces the bound CRM
    customer + is_new_customer denorm.

    The ``seed_conversation`` fixture (conftest.py) populates
    ``customer_id=00000000-0000-0000-0000-000000000999`` and
    ``is_new_customer=True``; this test asserts the wire shape carries both
    fields end-to-end via the GET /api/admin/conversations/{id} endpoint.

    Drives admin FE (Plan 7.3-05 Task 2) — the ConversationInfoCard renders
    a 'Customer ID' row + 'New customer' pill from these two fields.
    """
    resp = await client.get(
        f"/api/admin/conversations/{seed_conversation.id}",
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 200, f"unexpected: {resp.status_code} body={resp.text}"
    body = resp.json()
    assert "customer_id" in body["conversation"], (
        "Phase 7.3 D-17 regression: admin Detail wire shape MUST carry "
        "customer_id on the ConversationSummary payload."
    )
    assert (
        body["conversation"]["customer_id"]
        == "00000000-0000-0000-0000-000000000999"
    ), (
        "Phase 7.3 D-17 regression: customer_id must round-trip the "
        "Conversation row's customer_id column. Owner: "
        "app/persistence/repos/conversation.py::ConversationRepo.get_full_detail."
    )
    assert "is_new_customer" in body["conversation"], (
        "Phase 7.3 D-16 / D-18 regression: admin Detail wire shape MUST "
        "carry is_new_customer on the ConversationSummary payload."
    )
    assert body["conversation"]["is_new_customer"] is True, (
        "Phase 7.3 D-18 regression: is_new_customer must round-trip the "
        "Conversation row's denormalized boolean. Drives the 'New customer' "
        "pill in ConversationInfoCard."
    )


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


@pytest.mark.asyncio
async def test_chatkit_item_type_maps_to_role_in_admin_detail(
    client: AsyncClient,
    session: AsyncSession,
    valid_admin_jwt: str,
    seed_conversation: Conversation,
) -> None:
    """Phase 7.1 Gap 6 regression — ``data.type`` → ``role`` survives the REST contract.

    Phase 7 UAT (2026-05-05) found admin Detail rendering every ChatKit item
    with ``role="unknown"`` because the original code expected
    ``data["role"]`` but ChatKit writes ``data["type"]``. The admin Detail
    page filters ``it.role === "user"``, so the bug made user messages
    silently invisible — never threw, just disappeared.

    This test inserts ChatKit items with the canonical Phase 4+ shape
    (``data["type"] in {"user_message","assistant_message"}``) and asserts
    ``/api/admin/conversations/{id}`` returns the correct ``role`` strings
    via the ``_derive_role`` helper extracted to ``app.chatkit.decode``.

    A future agent reverting the type → role mapping fails here AND in
    ``test_chatkit_decode.py``.
    """
    conv = seed_conversation
    thread_id = str(conv.id)
    # ChatKitItem.thread_id is FK → chatkit_threads.id, so seed the parent
    # ChatKitThread first (mirrors the conftest seed_chatkit_items pattern).
    thread = ChatKitThread(
        id=thread_id,
        user_id="user_test",
        data={"id": thread_id, "title": None},
    )
    session.add(thread)
    await session.flush()
    items = [
        ChatKitItem(
            id="item_user_1",
            thread_id=thread_id,
            user_id="user_test",
            data={
                "type": "user_message",
                "content": [{"type": "input_text", "text": "hello"}],
            },
        ),
        ChatKitItem(
            id="item_assistant_1",
            thread_id=thread_id,
            user_id="user_test",
            data={
                "type": "assistant_message",
                "content": [{"type": "output_text", "text": "hi back"}],
            },
        ),
    ]
    session.add_all(items)
    await session.commit()

    resp = await client.get(
        f"/api/admin/conversations/{conv.id}", headers=_bearer(valid_admin_jwt)
    )
    assert resp.status_code == 200, (
        f"Gap 6 regression: admin Detail GET returned {resp.status_code}. "
        f"Owner: app/chatkit/decode.py + app/persistence/repos/conversation.py. "
        f"Body: {resp.text}"
    )
    body = resp.json()
    by_id = {it["id"]: it for it in body["chatkit_items"]}
    assert by_id["item_user_1"]["role"] == "user", (
        "Gap 6 regression: ChatKit user_message MUST map to role='user' in "
        "the admin Detail wire shape. Mapping owner: "
        "app/chatkit/decode.py::_derive_role. A failure here means the admin "
        "Detail page will silently drop user messages "
        "(filter `it.role === 'user'`)."
    )
    assert by_id["item_assistant_1"]["role"] == "assistant", (
        "Gap 6 regression: ChatKit assistant_message MUST map to "
        "role='assistant' in the admin Detail wire shape. Mapping owner: "
        "app/chatkit/decode.py::_derive_role."
    )


# ============================================================================
# Phase 7.2 item 21 — idle threshold lazy write fires on detail path (D-01/D-02)
# ============================================================================


@pytest.mark.asyncio
async def test_idle_conversation_transitions_to_ended_via_detail_path(
    client: AsyncClient,
    session: AsyncSession,
    valid_admin_jwt: str,
) -> None:
    """D-02 (Phase 7.2 item 21): the lazy ended_at write fires on
    GET /api/admin/conversations/{id} (detail path), not just list path.

    The WS snapshot frame reuses get_full_detail, so this test also covers WS.
    """
    last_activity = datetime.now(UTC) - timedelta(minutes=61)
    conv = Conversation(
        user_name="Dave",
        last_activity_at=last_activity,
        ended_at=None,
        customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'),
        is_new_customer=True,
    )
    session.add(conv)
    await session.commit()
    await session.refresh(conv)
    conv_id = conv.id

    resp = await client.get(
        f"/api/admin/conversations/{conv_id}",
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["conversation"]["status"] == "ended"

    session.expire_all()
    refreshed = await session.get(Conversation, conv_id)
    assert refreshed is not None
    assert refreshed.ended_at is not None
    assert abs((refreshed.ended_at - last_activity).total_seconds()) < 1
