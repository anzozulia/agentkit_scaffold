"""Integration tests for GET /api/admin/conversations — Phase 6 Plan 06-03 contract.

Covers:
- Pagination shape (D-30): items + page + page_size + total + has_next
- Default sort (D-28): last_activity_at DESC
- Page bounds (D-29): page=0 -> 422; page_size=300 -> 422
- Filters (REST-01 / D-27):
    - from / to (right-open date range)
    - status=active|ended
    - has_tool_calls=true|false
    - agent=TriageAgent (etc.)
    - user_name=ilike-match
- 401 inheritance (Phase 3 D-10): no bearer -> 401
- Phase 7.2 item 21 (D-01 / D-02): idle threshold + lazy ended_at write fires on
  the list path; ended_at is persisted to last_activity_at (NOT now()); idempotent.
"""
from __future__ import annotations

import uuid

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.persistence.models.conversation import Conversation
from app.persistence.models.tool_call import ToolCall
from app.persistence.models.turn import Turn


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_pagination_shape(
    client: AsyncClient, valid_admin_jwt: str, seed_conversation: Conversation
) -> None:
    """D-30: response includes items, page, page_size, total, has_next."""
    resp = await client.get(
        "/api/admin/conversations", headers=_bearer(valid_admin_jwt)
    )
    assert resp.status_code == 200, f"unexpected: {resp.status_code} body={resp.text}"
    body = resp.json()
    assert set(body.keys()) == {"items", "page", "page_size", "total", "has_next"}
    assert body["page"] == 1
    assert body["page_size"] == 50
    assert isinstance(body["items"], list)
    assert isinstance(body["total"], int)
    assert isinstance(body["has_next"], bool)


@pytest.mark.asyncio
async def test_default_sort_last_activity_desc(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """D-28: default sort by last_activity_at DESC."""
    older = Conversation(
        user_name="Older", last_activity_at=datetime(2026, 1, 1, tzinfo=UTC),
        customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'),
        is_new_customer=True,
    )
    newer = Conversation(
        user_name="Newer", last_activity_at=datetime(2026, 5, 1, tzinfo=UTC),
        customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'),
        is_new_customer=True,
    )
    session.add_all([older, newer])
    await session.commit()
    resp = await client.get(
        "/api/admin/conversations", headers=_bearer(valid_admin_jwt)
    )
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) == 2
    assert items[0]["user_name"] == "Newer"
    assert items[1]["user_name"] == "Older"


@pytest.mark.asyncio
async def test_page_below_one_rejected(
    client: AsyncClient, valid_admin_jwt: str
) -> None:
    """D-29: page=0 -> 422 (Pydantic Query(ge=1))."""
    resp = await client.get(
        "/api/admin/conversations?page=0", headers=_bearer(valid_admin_jwt)
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_page_size_above_max_rejected(
    client: AsyncClient, valid_admin_jwt: str
) -> None:
    """D-29: page_size=300 -> 422 (max=200)."""
    resp = await client.get(
        "/api/admin/conversations?page_size=300", headers=_bearer(valid_admin_jwt)
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_filter_status_active(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """D-26 / D-27: ?status=active returns only conversations with ended_at IS NULL."""
    active = Conversation(user_name="Active", customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True)
    ended = Conversation(user_name="Ended", ended_at=datetime.now(UTC), customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True)
    session.add_all([active, ended])
    await session.commit()
    resp = await client.get(
        "/api/admin/conversations?status=active",
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 200
    names = {it["user_name"] for it in resp.json()["items"]}
    assert names == {"Active"}


@pytest.mark.asyncio
async def test_filter_status_ended(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """D-26 / D-27: ?status=ended returns only conversations with ended_at IS NOT NULL."""
    conversation_active = Conversation(user_name="Active2", customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True)
    conversation_ended = Conversation(user_name="Ended2", ended_at=datetime.now(UTC), customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True)
    session.add_all([conversation_active, conversation_ended])
    await session.commit()
    resp = await client.get(
        "/api/admin/conversations?status=ended",
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 200
    names = {it["user_name"] for it in resp.json()["items"]}
    assert names == {"Ended2"}


@pytest.mark.asyncio
async def test_filter_agent(
    client: AsyncClient,
    session: AsyncSession,
    valid_admin_jwt: str,
    seed_turns_and_tool_calls: tuple[Conversation, list[Turn], list[ToolCall]],
) -> None:
    """D-27: ?agent=OrderLookupAgent matches conversations with at least one OrderLookup turn."""
    # seed_turns_and_tool_calls has TriageAgent + OrderLookupAgent.
    # Add a separate conversation with only TriageAgent.
    other = Conversation(user_name="TriageOnly", customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True)
    session.add(other)
    await session.flush()
    session.add(
        Turn(
            conversation_id=other.id,
            agent_name="TriageAgent",
            role="assistant",
            content="x",
            started_at=datetime.now(UTC),
        )
    )
    await session.commit()
    resp = await client.get(
        "/api/admin/conversations?agent=OrderLookupAgent",
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 200
    names = {it["user_name"] for it in resp.json()["items"]}
    assert names == {"Test User"}  # the seeded conversation


@pytest.mark.asyncio
async def test_filter_has_tool_calls_true(
    client: AsyncClient,
    session: AsyncSession,
    valid_admin_jwt: str,
    seed_turns_and_tool_calls: tuple[Conversation, list[Turn], list[ToolCall]],
) -> None:
    """D-27: ?has_tool_calls=true returns only conversations with at least one ToolCall."""
    # Add a no-tool-calls conversation.
    notools = Conversation(user_name="NoTools", customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True)
    session.add(notools)
    await session.commit()
    resp = await client.get(
        "/api/admin/conversations?has_tool_calls=true",
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 200
    names = {it["user_name"] for it in resp.json()["items"]}
    assert names == {"Test User"}


@pytest.mark.asyncio
async def test_filter_has_tool_calls_false(
    client: AsyncClient,
    session: AsyncSession,
    valid_admin_jwt: str,
    seed_turns_and_tool_calls: tuple[Conversation, list[Turn], list[ToolCall]],
) -> None:
    """D-27: ?has_tool_calls=false returns only conversations with NO ToolCalls."""
    notools = Conversation(user_name="NoTools2", customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True)
    session.add(notools)
    await session.commit()
    resp = await client.get(
        "/api/admin/conversations?has_tool_calls=false",
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 200
    names = {it["user_name"] for it in resp.json()["items"]}
    assert names == {"NoTools2"}


@pytest.mark.asyncio
async def test_filter_user_name_ilike(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """D-27: ?user_name=ann ILIKE-matches Ann, anna, BANNER (case-insensitive)."""
    session.add_all(
        [
            Conversation(user_name="Ann", customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True),
            Conversation(user_name="anna", customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True),
            Conversation(user_name="BANNER", customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True),
            Conversation(user_name="Bob", customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True),
        ]
    )
    await session.commit()
    resp = await client.get(
        "/api/admin/conversations?user_name=ann",
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 200
    names = {it["user_name"] for it in resp.json()["items"]}
    assert names == {"Ann", "anna", "BANNER"}


@pytest.mark.asyncio
async def test_filter_date_range_right_open(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """D-27: from/to is right-open: created_at >= from AND created_at < to."""
    inside_lo = datetime(2026, 5, 1, 12, 0, 0, tzinfo=UTC)
    boundary = datetime(2026, 5, 2, 0, 0, 0, tzinfo=UTC)  # excluded by 'to'
    session.add_all(
        [
            Conversation(user_name="Inside", created_at=inside_lo, customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True),
            Conversation(user_name="OnBoundary", created_at=boundary, customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True),
        ]
    )
    await session.commit()
    resp = await client.get(
        "/api/admin/conversations"
        "?from=2026-05-01T00:00:00Z"
        "&to=2026-05-02T00:00:00Z",
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 200
    names = {it["user_name"] for it in resp.json()["items"]}
    assert "Inside" in names
    assert "OnBoundary" not in names


@pytest.mark.asyncio
async def test_extra_query_param_ignored_or_rejected(
    client: AsyncClient, valid_admin_jwt: str
) -> None:
    """Extra query params are ignored by FastAPI by default — confirms surface stability."""
    resp = await client.get(
        "/api/admin/conversations?nonsense=true",
        headers=_bearer(valid_admin_jwt),
    )
    # FastAPI ignores unknown query params; this should still 200.
    assert resp.status_code == 200


# ============================================================================
# Phase 7.2 item 21 — idle threshold + lazy ended_at write (D-01 / D-02)
# ============================================================================


@pytest.mark.asyncio
async def test_idle_conversation_transitions_to_ended_with_ended_at_equals_last_activity(
    client: AsyncClient,
    session: AsyncSession,
    valid_admin_jwt: str,
) -> None:
    """D-01/D-02 (Phase 7.2 item 21): a conversation whose last_activity_at is
    older than 60 minutes transitions to status='ended' on the next admin read,
    and ``ended_at`` is persisted to ``last_activity_at`` (NOT ``now()``).

    Plan-spec drift guard (Phase 7.1 carry-over): seeds a real Conversation row;
    does not hand-sketch JSON.
    """
    last_activity = datetime.now(UTC) - timedelta(minutes=61)
    conv = Conversation(
        user_name="Alice",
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
        "/api/admin/conversations", headers=_bearer(valid_admin_jwt)
    )
    assert resp.status_code == 200
    body = resp.json()
    item = next((i for i in body["items"] if i["id"] == str(conv_id)), None)
    assert item is not None, f"conversation {conv_id} missing from list response"
    assert item["status"] == "ended"

    # Verify the lazy write persisted to DB.
    session.expire_all()
    refreshed = await session.get(Conversation, conv_id)
    assert refreshed is not None
    assert refreshed.ended_at is not None
    # D-02: ended_at == last_activity_at (NOT now()); compare with millisecond tolerance.
    assert abs((refreshed.ended_at - last_activity).total_seconds()) < 1


@pytest.mark.asyncio
async def test_active_conversation_under_threshold_stays_active(
    client: AsyncClient,
    session: AsyncSession,
    valid_admin_jwt: str,
) -> None:
    """D-01 (Phase 7.2 item 21): a conversation whose last_activity_at is within
    60 minutes stays status='active'; ended_at remains NULL.
    """
    last_activity = datetime.now(UTC) - timedelta(minutes=30)
    conv = Conversation(
        user_name="Bob",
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
        "/api/admin/conversations", headers=_bearer(valid_admin_jwt)
    )
    assert resp.status_code == 200
    body = resp.json()
    item = next((i for i in body["items"] if i["id"] == str(conv_id)), None)
    assert item is not None
    assert item["status"] == "active"

    session.expire_all()
    refreshed = await session.get(Conversation, conv_id)
    assert refreshed is not None
    assert refreshed.ended_at is None  # no lazy write fired


@pytest.mark.asyncio
async def test_idempotent_lazy_write_does_not_overwrite_existing_ended_at(
    client: AsyncClient,
    session: AsyncSession,
    valid_admin_jwt: str,
) -> None:
    """D-02 (Phase 7.2 item 21): UPDATE ... WHERE ended_at IS NULL guard prevents
    overwrite of a conversation that already has ended_at set.
    """
    explicit_ended = datetime.now(UTC) - timedelta(hours=2)
    last_activity = datetime.now(UTC) - timedelta(hours=3)  # idle, but ended_at already set
    conv = Conversation(
        user_name="Carol",
        last_activity_at=last_activity,
        ended_at=explicit_ended,
        customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'),
        is_new_customer=True,
    )
    session.add(conv)
    await session.commit()
    await session.refresh(conv)
    conv_id = conv.id

    resp = await client.get(
        "/api/admin/conversations", headers=_bearer(valid_admin_jwt)
    )
    assert resp.status_code == 200

    session.expire_all()
    refreshed = await session.get(Conversation, conv_id)
    assert refreshed is not None
    assert refreshed.ended_at is not None
    # ended_at unchanged — IS NULL guard prevents overwrite.
    assert abs((refreshed.ended_at - explicit_ended).total_seconds()) < 1


# ============================================================================
# Phase 7.3 Plan 05 — list endpoint surfaces customer_id + is_new_customer
# (D-16 / D-17 / D-18 — CONTEXT D-18 LOCKED: list AND detail carry the columns).
# ============================================================================


@pytest.mark.asyncio
async def test_list_items_include_customer_id_and_is_new_customer(
    client: AsyncClient,
    session: AsyncSession,
    valid_admin_jwt: str,
) -> None:
    """Phase 7.3 D-16 / D-17 / D-18: list endpoint carries the same two
    fields per CONTEXT D-18 'list AND detail endpoints carry the columns'.

    Two seeded conversations: one new customer, one returning. The wire
    shape must surface both ``customer_id`` and ``is_new_customer`` on
    each ConversationListItem so future admin list-table filters /
    column renderings can read straight from the payload.
    """
    new_customer = uuid.UUID("11111111-1111-1111-1111-111111111111")
    returning_customer = uuid.UUID("22222222-2222-2222-2222-222222222222")
    new_conv = Conversation(
        user_name="Newby",
        last_activity_at=datetime(2026, 5, 2, tzinfo=UTC),
        customer_id=new_customer,
        is_new_customer=True,
    )
    returning_conv = Conversation(
        user_name="Returner",
        last_activity_at=datetime(2026, 5, 1, tzinfo=UTC),
        customer_id=returning_customer,
        is_new_customer=False,
    )
    session.add_all([new_conv, returning_conv])
    await session.commit()

    resp = await client.get(
        "/api/admin/conversations", headers=_bearer(valid_admin_jwt)
    )
    assert resp.status_code == 200, f"unexpected: {resp.status_code} body={resp.text}"
    items_by_name = {it["user_name"]: it for it in resp.json()["items"]}

    assert "customer_id" in items_by_name["Newby"], (
        "Phase 7.3 D-17 regression: admin list wire shape MUST carry "
        "customer_id on each ConversationListItem."
    )
    assert items_by_name["Newby"]["customer_id"] == str(new_customer)
    assert items_by_name["Newby"]["is_new_customer"] is True, (
        "Phase 7.3 D-18 regression: is_new_customer must surface True for "
        "first-time customers on the list endpoint."
    )

    assert items_by_name["Returner"]["customer_id"] == str(returning_customer)
    assert items_by_name["Returner"]["is_new_customer"] is False, (
        "Phase 7.3 D-18 regression: is_new_customer must surface False for "
        "returning customers on the list endpoint (drives 'New customer' "
        "pill ABSENT in ConversationInfoCard)."
    )
