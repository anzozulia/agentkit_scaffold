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
from collections.abc import AsyncIterator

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
    tool_call,
    turn,
)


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
            "TRUNCATE TABLE chatkit_attachments, chatkit_items, chatkit_threads, "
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
