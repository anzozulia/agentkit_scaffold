"""Pytest fixtures for the Phase 3+ backend test suite.

Strategy (D-16, mirror of services/crm/tests/conftest.py):
- One real Postgres test database (`agentkit_test`) created by infra/postgres/init.sql (Plan 01).
- Per-test TRUNCATE so tests are isolated without per-test DB recreation cost.
- Async client for endpoint tests via httpx.AsyncClient(transport=ASGITransport(app=app)).

Deviations from CRM precedent:
- All references to CRM tables → backend tables (7 tables: admin_users, agent_configs,
  conversations, turns, tool_calls, chatkit_threads, chatkit_items).
- TRUNCATE order: chatkit_items → chatkit_threads → tool_calls → turns → conversations
  → agent_configs → admin_users (FK-reverse to satisfy CASCADE rules).
- Import block: `from app.persistence.models import (admin_user, agent_config, ...)` per Plan 03.

Pitfall I (CRM Plan 10 deviation Rule 1): under asyncio_mode='auto', async fixtures
MUST use @pytest_asyncio.fixture, NOT @pytest.fixture (silent fixture skip otherwise).
All async fixtures use loop_scope="session" so they share ONE event loop; NullPool
on the engine guards against asyncpg's per-connection task tracking edge cases.

T-2-10-01 mirror: refuse to run unless BACKEND_TEST_DATABASE_URL is set AND ends
with `_test` — prevents accidentally wiping the production-ish agentkit DB.

Schema-creation trade-off: tests use Base.metadata.create_all (faster) NOT
alembic upgrade head. Migration correctness is verified separately by
tests/test_migration_schema.py (this plan) which DOES run alembic against a
fresh DB. Tests must NOT depend on Alembic-only constraint names — assert on
column shapes/values, not on Postgres type-name identifiers.
"""
from __future__ import annotations

import os
import time
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import jwt as pyjwt
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.auth.jwt import encode_token
from app.auth.passwords import hash_password
from app.main import app
from app.persistence.base import Base

# Import all models so Base.metadata picks them up before create_all (Plan 03 + Pitfall #9).
# Plan 04-04 added chatkit_attachment; plan 04-05 needs it for store round-trip tests.
from app.persistence.models import (  # noqa: F401
    admin_user,
    agent_config,
    chatkit_attachment,
    chatkit_item,
    chatkit_thread,
    conversation,
    run_item,
    tool_call,
    turn,
)
from app.persistence.models.admin_user import AdminUser
from app.persistence.models.chatkit_item import ChatKitItem
from app.persistence.models.chatkit_thread import ChatKitThread
from app.persistence.models.conversation import Conversation
from app.persistence.models.tool_call import ToolCall
from app.persistence.models.turn import Turn
from app.settings import settings


# Plan 10 deviation Rule 1 (backend): the CRM precedent uses a session-scoped
# engine + loop_scope="session" on every async fixture. In the backend image
# (SQLAlchemy 2.0.49 + asyncpg 0.31 + pytest-asyncio 1.3.0 under
# asyncio_mode="auto"), `loop_scope="session"` does NOT actually share the
# event loop between the engine fixture and per-test fixtures — they end up
# on different loops, and the asyncpg connection acquired by the test session
# can't be released cleanly when its checkin lands on a closed loop ->
# RuntimeError: Event loop is closed during pytest teardown's gc.collect().
#
# Function-scope engine sidesteps the cross-loop problem entirely: each test
# builds + disposes its own engine on its own loop. The cost is ~50ms per
# test for create_async_engine + NullPool's connect-on-demand; the suite
# stays fast because Base.metadata.create_all is also per-test and only
# runs DDL when the schema isn't already present (Postgres CREATE TABLE IF
# NOT EXISTS via SQLAlchemy's checkfirst=True default).
#
# create_all is only DDL-side; rows persist between tests and are scrubbed
# by the per-test TRUNCATE in _truncate_all (called by both `session` and
# `client` fixtures).
@pytest_asyncio.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    """Function-scoped engine against agentkit_test (D-16, Plan 10 Rule 1)."""
    url = os.environ.get("BACKEND_TEST_DATABASE_URL")
    assert url, "BACKEND_TEST_DATABASE_URL must be set for tests (Plan 01 .env activation)"
    assert "_test" in url, f"Refusing to run tests against non-test DB: {url}"
    engine = create_async_engine(url, poolclass=NullPool)
    # Test schema is created via Base.metadata.create_all for speed.
    # checkfirst=True is the default — second-and-later tests skip DDL when
    # the schema already exists. Migration correctness is verified separately
    # by tests/test_migration_schema.py (this plan) which asserts the metadata
    # shape; the alembic chain itself is exercised by `make migrate-backend`.
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


async def _truncate_all(engine: AsyncEngine) -> None:
    """Wipe all 8 backend tables — used by both session and client fixtures so
    every test (whether it uses a direct session or only the HTTP client)
    starts against a clean DB. CRM Plan 10 deviation Rule 1: without this in
    the client fixture, tests leak state between runs.

    Order matters: child tables before parents (FK reverse) to satisfy
    CASCADE constraints. ``chatkit_attachments`` (plan 04-04) holds an FK to
    ``conversations.id`` — must wipe before conversations.

    Plan 10 deviation Rule 1: use engine.begin() (not a sessionmaker) — same
    asyncpg-pool-teardown reasoning as in the `session` fixture; engine.begin()
    yields a Connection inside an `async with` whose __aexit__ commits + closes
    while the loop is still alive. Avoids the "Event loop is closed" GC race
    that the sessionmaker path triggers under NullPool here.
    """
    async with engine.begin() as conn:
        await conn.execute(text(
            "TRUNCATE TABLE run_items, chatkit_attachments, chatkit_items, chatkit_threads, "
            "tool_calls, turns, conversations, agent_configs, admin_users "
            "RESTART IDENTITY CASCADE"
        ))


@pytest_asyncio.fixture
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Per-test transactional session. TRUNCATE before yield for isolation.

    Function-scoped on its own loop (matches engine scope per Plan 10 Rule 1).
    `async with sessionmaker() as s` cleanup runs while the loop is still alive,
    so the connection is released cleanly without GC-time race.
    """
    await _truncate_all(engine)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    async with sessionmaker() as s:
        yield s


@pytest_asyncio.fixture
async def client(engine: AsyncEngine) -> AsyncIterator[AsyncClient]:
    """In-process async HTTP client wired to the test engine.

    TRUNCATEs before yielding so client-only tests (no session fixture) start
    against a clean DB. When a test requests BOTH `client` and `session`,
    both fixtures TRUNCATE — idempotent.

    Also binds ``app.state.chatkit_server`` (Phase 4 plan 04-09) — production
    sets this in the lifespan startup block, but ASGITransport(app=app) does
    NOT run the lifespan, so handlers reading ``request.app.state.chatkit_server``
    (e.g. /api/chatkit, /api/chatkit/attachments/*) get an AttributeError
    without this manual bind. Mirrors how the engine + sessionmaker are bound
    above.

    Phase 5 lockstep (per STATE.md "[Phase 04]: Plan 04-09"): ASGITransport
    does NOT run the FastAPI lifespan, so the production-bound ``app.state``
    attrs added in plan 05-06's lifespan extension MUST also be set manually
    here for handlers reading ``request.app.state.{bus,crm_client,available_models}``
    (Phase 5 chatkit endpoint, Phase 6 admin endpoints) to work under
    ASGITransport. Tests that need real CRM behaviour use ``httpx.MockTransport``
    in the test body (per ``tests/test_crm_client.py``); the sentinel
    AsyncClient bound here will surface ``transport_error`` dicts (D-15
    error-as-tool-result) for tests that accidentally hit it.
    """
    # Local import to avoid module-load-time cycles + so this fixture remains
    # usable in test files that don't otherwise import AgentKitServer.
    import httpx as _httpx

    from app.chatkit.server import AgentKitServer
    from app.crm.client import CrmClient
    from app.pubsub.bus import ConversationBus

    await _truncate_all(engine)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    app.state.engine = engine
    app.state.sessionmaker = sessionmaker
    app.state.chatkit_server = AgentKitServer()

    # Phase 5 lockstep — ConversationBus is a no-arg in-process pubsub.
    app.state.bus = ConversationBus()

    # Phase 5 lockstep — sentinel CRM HTTP client bound to a non-routable URL.
    # Tests exercising real CRM behaviour install httpx.MockTransport in the
    # test body; tests that don't need the CRM see transport_error dicts
    # (D-15 error-as-tool-result), not AttributeError.
    _crm_http = _httpx.AsyncClient(base_url="http://crm-test:8000", timeout=10.0)
    app.state.crm_client = CrmClient(_crm_http)

    # Phase 7.3 — POST /api/chatkit/session calls
    # ``app.state.crm_client.lookup_customer`` synchronously before INSERTing
    # the Conversation row (D-01 / D-07). The sentinel CrmClient above would
    # raise a real httpx.ConnectError against the non-routable URL — every
    # session-test would 503. Default to a stable mock that returns a fixed
    # customer_id and ``created=True``; tests that need 503 / idempotency /
    # specific lookup shapes override ``app.state.crm_client.lookup_customer``
    # in the test body. Mirrors how Phase 5 set up `app.state.bus` /
    # `app.state.available_models` defaults.
    async def _default_lookup(name: str) -> dict:
        # WR-01: assert the call site actually passes a non-empty string. The
        # mock previously echoed back whatever it was handed (including "" or
        # non-str values), so a regression that passed a malformed name to
        # CrmClient.lookup_customer would silently 200 instead of failing.
        # Tightening here catches the bug at the test boundary instead of
        # leaving it to surface only in production.
        assert isinstance(name, str), (
            f"_default_lookup expected str, got {type(name).__name__}: {name!r}"
        )
        assert name.strip(), (
            f"_default_lookup expected non-empty name, got {name!r}"
        )
        return {
            "customer": {
                "id": "00000000-0000-0000-0000-000000000111",
                "name": name,
                "email": f"{name.lower().replace(' ', '-')}@demo.local",
                "created_at": "2026-05-06T00:00:00Z",
            },
            "created": True,
        }

    app.state.crm_client.lookup_customer = _default_lookup  # type: ignore[method-assign]

    # Phase 5 lockstep — D-04 fallback model list. Tests exercising the
    # catalog flow override via direct ``app.state.available_models = [...]``
    # in the test body.
    app.state.available_models = ["gpt-5.4", "gpt-5.4-mini"]

    transport = ASGITransport(app=app)
    try:
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac
    finally:
        # Best-effort close of the sentinel CRM client (mirrors the production
        # lifespan finally block).
        try:
            await _crm_http.aclose()
        except Exception:  # noqa: BLE001
            pass


# ============================================================================
# Phase 6 fixtures (Plan 06-01) — seed helpers + JWT helpers for admin REST/WS
# tests. Follow the no-`session.refresh()` discipline established by
# test_auth_login.py::_seed_admin (asyncpg pool teardown vs FastAPI dep stack).
# ============================================================================


@pytest_asyncio.fixture
async def seed_conversation(session: AsyncSession) -> Conversation:
    """Seed: 1 Conversation row. Returns the conv with .id populated.

    Direct ORM insert per RESEARCH §"Test Fixture Strategy Decision" — does NOT
    invoke PersistRunHooks (avoids Phase 5 surface coupling). NO session.refresh()
    per test_auth_login.py asyncpg-pool-teardown discipline.

    Phase 7.3: ``customer_id`` + ``is_new_customer`` are NOT NULL since the
    Phase 7.3 migration; populate with a fixed test customer_id and
    is_new_customer=True so existing tests that depend on this fixture
    (admin REST/WS, attachments, persist-run-hooks) keep working without
    each test having to thread the new fields manually.
    """
    conv = Conversation(
        user_name="Test User",
        customer_id=uuid.UUID("00000000-0000-0000-0000-000000000999"),
        is_new_customer=True,
    )
    session.add(conv)
    await session.flush()
    # last_activity_at is NOT NULL via client-side default in the Conversation
    # model; if your test needs a known value, override after flush:
    # conv.last_activity_at = datetime(2026, 5, 1, 10, 0, 0, tzinfo=UTC)
    await session.commit()
    return conv


@pytest_asyncio.fixture
async def seed_turns_and_tool_calls(
    session: AsyncSession, seed_conversation: Conversation
) -> tuple[Conversation, list[Turn], list[ToolCall]]:
    """Seed: 1 conversation + 2 Turns + 1 ToolCall.

    Turn timings deterministic for stats percentile_cont assertions:
        turn1: duration_ms=12   (TriageAgent — short routing turn)
        turn2: duration_ms=3350 (OrderLookupAgent — long tool-using turn)
    p50 (median of [12, 3350]) ~= 1681; p95 ~= 3350. Plan 06-05 stats tests rely
    on these.
    """
    turn1 = Turn(
        conversation_id=seed_conversation.id,
        agent_name="TriageAgent",
        role="assistant",
        content="Routing to OrderLookup...",
        started_at=datetime(2026, 5, 1, 10, 0, 0, tzinfo=UTC),
        completed_at=datetime(2026, 5, 1, 10, 0, 0, 12000, tzinfo=UTC),
        duration_ms=12,
        model="gpt-5.4",
        input_tokens=50,
        output_tokens=20,
        total_tokens=70,
    )
    turn2 = Turn(
        conversation_id=seed_conversation.id,
        agent_name="OrderLookupAgent",
        role="assistant",
        content="Your order #abc is shipped.",
        started_at=datetime(2026, 5, 1, 10, 0, 0, 50000, tzinfo=UTC),
        completed_at=datetime(2026, 5, 1, 10, 0, 3, 400000, tzinfo=UTC),
        duration_ms=3350,
        model="gpt-5.4-mini",
        input_tokens=120,
        output_tokens=40,
        total_tokens=160,
    )
    session.add_all([turn1, turn2])
    await session.flush()
    # Variable named tc to avoid F811 shadowing the `tool_call` module imported
    # at the top of the file (registered with Base.metadata for create_all).
    tc = ToolCall(
        turn_id=turn2.id,
        tool_name="get_order_status",
        arguments_json={"order_id": "abc"},
        result_json={"status": "shipped"},
        started_at=datetime(2026, 5, 1, 10, 0, 1, tzinfo=UTC),
        completed_at=datetime(2026, 5, 1, 10, 0, 1, 200000, tzinfo=UTC),
        duration_ms=200,
    )
    session.add(tc)
    await session.commit()
    return seed_conversation, [turn1, turn2], [tc]


@pytest_asyncio.fixture
async def seed_chatkit_items(
    session: AsyncSession, seed_conversation: Conversation
) -> list[ChatKitItem]:
    """Seed 2 ChatKit items (1 user + 1 assistant) for the same conversation.

    chatkit_items.thread_id is FK → chatkit_threads.id (NOT conversations.id),
    so the fixture seeds a ChatKitThread row first using the conversation id
    as the string PK (ARCHITECTURE §3.5: thread_id == str(conversation.id)).

    Deviation from PLAN-as-written (Rule 3 — blocking issue): the plan-spec
    fixture body inserts items directly with thread_id=str(seed_conversation.id)
    but that violates the FK constraint chatkit_items.thread_id →
    chatkit_threads.id. Adding the ChatKitThread seed makes the fixture
    actually runnable; production-side PgChatKitStore.save_thread() always
    runs before save_item() (Plan 04-05 contract), so the test fixture mirrors
    the same ordering invariant.
    """
    thread_id = str(seed_conversation.id)
    thread = ChatKitThread(
        id=thread_id,
        user_id="user_test",
        data={"id": thread_id, "title": None},
    )
    session.add(thread)
    await session.flush()
    items = [
        ChatKitItem(
            id="msg_user_001",
            thread_id=thread_id,
            user_id="user_test",
            data={
                "role": "user",
                "content": [{"type": "input_text", "text": "Where is my order?"}],
            },
        ),
        ChatKitItem(
            id="msg_asst_001",
            thread_id=thread_id,
            user_id="user_test",
            data={
                "role": "assistant",
                "content": [{"type": "output_text", "text": "Your order is shipped."}],
            },
        ),
    ]
    session.add_all(items)
    await session.commit()
    return items


@pytest_asyncio.fixture
async def valid_admin_jwt(session: AsyncSession) -> str:
    """Mint a JWT for a freshly-seeded admin row.

    Returns the raw JWT string (NO 'Bearer ' prefix). Tests prepend:
        - 'Bearer ' for HTTP Authorization header
        - 'Bearer.' for WS Sec-WebSocket-Protocol subprotocol
    """
    admin = AdminUser(
        email="ws-admin@example.com",
        password_hash=hash_password("any-password-here"),
    )
    session.add(admin)
    await session.commit()
    token, _ = encode_token(admin.id, admin.email)
    return token


@pytest_asyncio.fixture
async def expired_admin_jwt(session: AsyncSession) -> str:
    """JWT with exp 1 hour in the past. For WS auth-rejection test (close 1008)."""
    admin = AdminUser(
        email="expired@example.com",
        password_hash=hash_password("any-password-here"),
    )
    session.add(admin)
    await session.commit()
    expired_payload = {
        "sub": str(admin.id),
        "email": admin.email,
        "iat": int(time.time()) - 7200,
        "exp": int(time.time()) - 3600,
    }
    secret = settings.jwt_secret.get_secret_value()
    return pyjwt.encode(expired_payload, secret, algorithm="HS256")


@pytest_asyncio.fixture
async def unknown_admin_jwt() -> str:
    """JWT minted for a UUID with NO admin_users row.

    Tests the 'unknown admin' path of authenticate_ws (close 1008 'unknown admin').
    No DB row written; UUID never resolves on lookup.
    """
    nonexistent_id = uuid.uuid4()
    token, _ = encode_token(nonexistent_id, "ghost@example.com")
    return token
