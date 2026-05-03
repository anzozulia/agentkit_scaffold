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
from app.persistence.models import (  # noqa: F401
    admin_user,
    agent_config,
    chatkit_item,
    chatkit_thread,
    conversation,
    tool_call,
    turn,
)


# CRM Plan 10 deviation Rule 1 (carried verbatim): pytest-asyncio 1.3+ defaults to
# function-scoped event loops. A session-scoped asyncpg engine binds its connection
# pool to the engine fixture's loop; per-test loops then raise "attached to a
# different loop". Two fixes are layered:
#  (a) `loop_scope="session"` on every async fixture so they share ONE loop;
#  (b) NullPool on the engine so SQLAlchemy never reuses an asyncpg connection
#      across distinct event loops (defensive — even within one session loop,
#      pool checkin/out across tests has historically interacted badly with
#      asyncpg's per-connection task tracking).
# This keeps the engine session-scoped for speed while remaining loop-safe.
@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def engine() -> AsyncIterator[AsyncEngine]:
    """Session-scoped engine against agentkit_test (D-16)."""
    url = os.environ.get("BACKEND_TEST_DATABASE_URL")
    assert url, "BACKEND_TEST_DATABASE_URL must be set for tests (Plan 01 .env activation)"
    assert "_test" in url, f"Refusing to run tests against non-test DB: {url}"
    engine = create_async_engine(url, poolclass=NullPool)
    # Test schema is created via Base.metadata.create_all for speed.
    # Migration correctness is verified by tests/test_migration_schema.py
    # (this plan) which runs `alembic upgrade head` against a fresh DB and
    # asserts len(target_metadata.tables) == 7. Functional tests rely on
    # create_all to keep iteration cycle fast.
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


async def _truncate_all(engine: AsyncEngine) -> None:
    """Wipe all 7 backend tables — used by both session and client fixtures so
    every test (whether it uses a direct session or only the HTTP client)
    starts against a clean DB. CRM Plan 10 deviation Rule 1: without this in
    the client fixture, tests leak state between runs.

    Order matters: child tables before parents (FK reverse) to satisfy
    CASCADE constraints.
    """
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    async with sessionmaker() as s:
        await s.execute(text(
            "TRUNCATE TABLE chatkit_items, chatkit_threads, tool_calls, "
            "turns, conversations, agent_configs, admin_users "
            "RESTART IDENTITY CASCADE"
        ))
        await s.commit()


@pytest_asyncio.fixture(loop_scope="session")
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Per-test transactional session. TRUNCATE between tests for isolation."""
    await _truncate_all(engine)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    async with sessionmaker() as s:
        yield s


@pytest_asyncio.fixture(loop_scope="session")
async def client(engine: AsyncEngine) -> AsyncIterator[AsyncClient]:
    """In-process async HTTP client wired to the test engine.

    TRUNCATEs before yielding so client-only tests (no session fixture) start
    against a clean DB. When a test requests BOTH `client` and `session`,
    both fixtures TRUNCATE — that's a no-op idempotent wipe; the second
    TRUNCATE just re-clears already-empty tables.
    """
    await _truncate_all(engine)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    app.state.engine = engine
    app.state.sessionmaker = sessionmaker
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
