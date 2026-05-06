"""Integration tests for POST /api/chatkit/session — CHAT-03 + D-19 LOCKED.

Per CONTEXT.md ``<post_research_reconciliation>`` D-19:

- Self-hosted ChatKit, cookie-only auth.
- POST /session returns ``{conversation_id}`` ONLY — no opaque-token field.
- No call to the OpenAI-hosted ChatKit session factory during session creation.

Test surface:

- 1 happy path (200 + cookie + Conversation row + body shape)
- 1 D-19 regression guard (response body has NO opaque-token key)
- 1 row-insertion check
- 5 422 cases (missing / empty / whitespace-only / oversize / extra field)
- 1 atomicity check (two calls produce two Conversations with distinct IDs)

9 tests total — exceeds the >=6 minimum from VALIDATION.md Wave 0.

Note on Wave 3 ordering: this test file requires both:

1. plan 04-08 (this plan) — defines the routes.
2. plan 04-09 — mounts the routes on app.main.app via app.include_router(...).

The executor must run this test AFTER plan 04-09 lands. Plan 04-09's
verification block re-runs this file as part of its smoke check.
"""
from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.user_session import COOKIE_NAME
from app.persistence.models.conversation import Conversation

# ---------------------------------------------------------------------------
# Happy path — 200 + cookie + body shape
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_session_returns_200_with_conversation_id_and_sets_cookie(
    client: AsyncClient,
) -> None:
    """POST /api/chatkit/session with valid {user_name} -> 200 + cookie set + valid UUID body.

    D-02 + D-04: response carries Set-Cookie header with COOKIE_NAME.
    D-19: response body is {conversation_id: <uuid-str>}.
    """
    resp = await client.post("/api/chatkit/session", json={"user_name": "Alice"})
    assert resp.status_code == 200, f"unexpected: {resp.status_code} body={resp.text}"
    body = resp.json()
    assert "conversation_id" in body, f"missing conversation_id; got {body}"
    # conversation_id is a UUID string
    parsed = uuid.UUID(body["conversation_id"])
    assert parsed.version == 4, f"expected UUID v4, got version {parsed.version}"
    # Set-Cookie header set with the user-session cookie
    assert COOKIE_NAME in resp.cookies, (
        f"expected {COOKIE_NAME} cookie, got {dict(resp.cookies)}"
    )
    # Cookie value is non-empty
    cookie_value = resp.cookies[COOKIE_NAME]
    assert cookie_value, "agentkit_user_session cookie is empty"


# ---------------------------------------------------------------------------
# D-19 regression guard — response body has NO opaque-token field
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_session_response_does_not_contain_client_secret(
    client: AsyncClient,
) -> None:
    """D-19 LOCKED — self-hosted ChatKit. NO opaque short-lived token minted;
    response body is ``{conversation_id}`` ONLY.

    Regression guard: if a future commit re-introduces the OpenAI-hosted ChatKit
    session factory and adds an opaque-token field to the response, this test
    fires.
    """
    resp = await client.post("/api/chatkit/session", json={"user_name": "Alice"})
    assert resp.status_code == 200
    body = resp.json()
    assert "client_secret" not in body, (
        f"D-19 regression: response should NOT contain client_secret; got {body}"
    )
    # Defensive: also verify no openai-style token field surfaced under another name
    forbidden_keys = {"client_secret", "secret", "openai_secret", "expires_at"}
    leaked = forbidden_keys & set(body.keys())
    assert not leaked, f"D-19 regression: forbidden keys present: {leaked}"


# ---------------------------------------------------------------------------
# Row insertion check — Conversation row inserted with the right user_name
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_session_inserts_conversation_row(
    client: AsyncClient,
    session: AsyncSession,
) -> None:
    """The 200 response is backed by an INSERTed Conversation row."""
    resp = await client.post("/api/chatkit/session", json={"user_name": "Alice"})
    assert resp.status_code == 200
    conversation_id = uuid.UUID(resp.json()["conversation_id"])
    # Confirm the row was inserted
    row = await session.execute(
        select(Conversation).where(Conversation.id == conversation_id),
    )
    instance = row.scalar_one_or_none()
    assert instance is not None, "Conversation row not inserted"
    assert instance.user_name == "Alice"
    assert instance.id == conversation_id


# ---------------------------------------------------------------------------
# 422 — missing user_name field
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_session_returns_422_on_missing_user_name(
    client: AsyncClient,
) -> None:
    """Empty body -> 422 (Pydantic v2 missing required field)."""
    resp = await client.post("/api/chatkit/session", json={})
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# 422 — empty user_name (length 0)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_session_returns_422_on_empty_user_name(
    client: AsyncClient,
) -> None:
    """Empty string fails StringConstraints(min_length=1) -> 422."""
    resp = await client.post("/api/chatkit/session", json={"user_name": ""})
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# 422 — whitespace-only user_name (Pydantic strips, then min_length=1 fires)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_session_returns_422_on_whitespace_only_user_name(
    client: AsyncClient,
) -> None:
    """Whitespace-only fails after strip_whitespace=True + min_length=1 -> 422."""
    resp = await client.post("/api/chatkit/session", json={"user_name": "   "})
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# 422 — oversize user_name (256 chars exceeds max_length=255)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_session_returns_422_on_oversize_user_name(
    client: AsyncClient,
) -> None:
    """256 chars exceeds StringConstraints(max_length=255) -> 422."""
    oversize = "x" * 256
    resp = await client.post("/api/chatkit/session", json={"user_name": oversize})
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# 422 — extra field (extra='forbid' on the schema)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_session_returns_422_on_extra_field(
    client: AsyncClient,
) -> None:
    """SessionCreateRequest has extra='forbid'; extra fields -> 422."""
    resp = await client.post("/api/chatkit/session", json={"user_name": "Alice", "extra": "field"})
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Atomicity — two calls same name produce two distinct Conversations
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_session_two_calls_same_name_create_two_conversations(
    client: AsyncClient,
    session: AsyncSession,
) -> None:
    """Each session POST creates an INDEPENDENT Conversation row.

    Two users named "Alice" produce two distinct conversations — there is no
    de-duplication on user_name. The cookie binds to whichever conversation_id
    was minted by THIS POST, so subsequent /api/chatkit calls via that cookie
    operate on the right conversation.
    """
    resp1 = await client.post("/api/chatkit/session", json={"user_name": "Alice"})
    # The first call set a cookie; clear the client's cookie jar so the second
    # call truly creates a NEW session (otherwise httpx auto-forwards the cookie
    # but the session endpoint doesn't read it anyway — the test is asserting on
    # the row count, not cookie handling).
    client.cookies.clear()
    resp2 = await client.post("/api/chatkit/session", json={"user_name": "Alice"})
    assert resp1.status_code == 200
    assert resp2.status_code == 200
    cid1 = resp1.json()["conversation_id"]
    cid2 = resp2.json()["conversation_id"]
    assert cid1 != cid2, "two session POSTs should produce distinct conversation_ids"
    # Verify both rows exist in DB
    result = await session.execute(
        select(Conversation).where(Conversation.user_name == "Alice"),
    )
    rows = result.scalars().all()
    assert len(rows) == 2, f"expected 2 Conversation rows for Alice, got {len(rows)}"


# ---------------------------------------------------------------------------
# Phase 7.3 D-15 / D-16: customer_id + is_new_customer persisted
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_session_persists_customer_id_and_is_new_customer(
    client: AsyncClient,
    session: AsyncSession,
) -> None:
    """Phase 7.3 D-15 / D-16: customer_id + is_new_customer persisted on Conversation.

    Uses the conftest default ``_default_lookup`` which returns the fixed
    customer_id ``00000000-0000-0000-0000-000000000111`` and ``created=True``.
    """
    resp = await client.post("/api/chatkit/session", json={"user_name": "Alice"})
    assert resp.status_code == 200, f"unexpected: {resp.status_code} body={resp.text}"
    conv_id = uuid.UUID(resp.json()["conversation_id"])
    row = (
        await session.execute(
            select(Conversation).where(Conversation.id == conv_id),
        )
    ).scalar_one()
    assert row.customer_id == uuid.UUID(
        "00000000-0000-0000-0000-000000000111",
    ), f"expected fixed customer_id, got {row.customer_id}"
    assert row.is_new_customer is True


# ---------------------------------------------------------------------------
# Phase 7.3 D-07: CRM HTTPError -> 503 with locked detail string
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_session_503_when_crm_unreachable(
    client: AsyncClient,
) -> None:
    """Phase 7.3 D-07 LOCKED: CRM HTTPError -> 503 + 'Identity service unavailable; retry'."""
    import httpx as _httpx

    from app.main import app

    async def _raise(_: str) -> dict:
        raise _httpx.ConnectError("CRM unreachable")

    # Override the conftest default lookup for this test only. ASGITransport
    # binds the same `app` module-level instance the conftest configured, so
    # mutating `app.state.crm_client.lookup_customer` here propagates into
    # the next request.
    app.state.crm_client.lookup_customer = _raise  # type: ignore[method-assign]

    resp = await client.post("/api/chatkit/session", json={"user_name": "Alice"})
    assert resp.status_code == 503, (
        f"expected 503 on CRM unreach; got {resp.status_code} body={resp.text}"
    )
    assert resp.json()["detail"] == "Identity service unavailable; retry"


# ---------------------------------------------------------------------------
# Phase 7.3 D-01 / D-02: idempotent CRM lookup -> same Conversation.customer_id
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_session_idempotent_lookup_returns_same_customer_id(
    client: AsyncClient,
    session: AsyncSession,
) -> None:
    """Phase 7.3 D-01 / D-02: two /session calls with the same user_name resolve
    to the same Conversation.customer_id (mock simulates CRM idempotency).

    is_new_customer is True on the first call (CRM returned ``created=True``)
    and False on the second (CRM returned ``created=False``).
    """
    from app.main import app

    fixed_id = "00000000-0000-0000-0000-000000000222"
    call_count = 0

    async def _mock(name: str) -> dict:
        nonlocal call_count
        call_count += 1
        return {
            "customer": {
                "id": fixed_id,
                "name": name,
                "email": "alice@demo.local",
                "created_at": "2026-05-06T00:00:00Z",
            },
            "created": call_count == 1,  # first call creates; second is returning
        }

    app.state.crm_client.lookup_customer = _mock  # type: ignore[method-assign]

    resp1 = await client.post("/api/chatkit/session", json={"user_name": "Alice"})
    client.cookies.clear()
    resp2 = await client.post("/api/chatkit/session", json={"user_name": "Alice"})
    assert resp1.status_code == 200
    assert resp2.status_code == 200

    conv1 = (
        await session.execute(
            select(Conversation).where(
                Conversation.id == uuid.UUID(resp1.json()["conversation_id"]),
            ),
        )
    ).scalar_one()
    conv2 = (
        await session.execute(
            select(Conversation).where(
                Conversation.id == uuid.UUID(resp2.json()["conversation_id"]),
            ),
        )
    ).scalar_one()
    assert conv1.customer_id == conv2.customer_id == uuid.UUID(fixed_id)
    assert conv1.is_new_customer is True
    assert conv2.is_new_customer is False
