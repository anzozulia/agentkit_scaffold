"""Pytest fixtures for the CRM Phase 2+ test suite.

Strategy (D-15):
- One real Postgres test database (`agentkit_crm_test`) created by infra/postgres/init.sql.
- Per-test TRUNCATE so tests are isolated without per-test DB recreation cost.
- Async client for endpoint tests via httpx.AsyncClient(transport=ASGITransport(app=app)).

Additive Pitfall I: under asyncio_mode='auto', async fixtures MUST use
@pytest_asyncio.fixture, NOT @pytest.fixture (silent fixture skip otherwise).

T-2-10-01 mitigation: refuse to run unless CRM_TEST_DATABASE_URL is set AND
ends with `_test` — prevents accidentally wiping the production-ish
agentkit_crm DB.

Schema-creation trade-off: tests use Base.metadata.create_all (faster) NOT
alembic upgrade head. Tests must NOT depend on Alembic-only constraint names
or named-ENUM type identifiers — assert on enum VALUES, not on Postgres type
names. Migration correctness is verified separately by Plan 05 Task 3
(checkpoint:human-verify) and the autogenerate noop_check_no_changes gate.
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

# Import all models so Base.metadata picks them up before create_all.
from app.models import customer, order, product, return_  # noqa: F401
from app.models.base import Base


# Plan 10 deviation Rule 1: pytest-asyncio 1.3+ defaults to function-scoped event
# loops. A session-scoped asyncpg engine binds its connection pool to the engine
# fixture's loop; per-test loops then raise "attached to a different loop". Two
# fixes are layered:
#  (a) `loop_scope="session"` on every async fixture so they share ONE loop;
#  (b) NullPool on the engine so SQLAlchemy never reuses an asyncpg connection
#      across distinct event loops (defensive — even within one session loop,
#      pool checkin/out across tests has historically interacted badly with
#      asyncpg's per-connection task tracking).
# This keeps the engine session-scoped for speed while remaining loop-safe.
@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def engine() -> AsyncIterator[AsyncEngine]:
    """Session-scoped engine against agentkit_crm_test (D-15)."""
    url = os.environ.get("CRM_TEST_DATABASE_URL")
    assert url, "CRM_TEST_DATABASE_URL must be set for tests (Plan 02 Task 3)"
    assert "_test" in url, f"Refusing to run tests against non-test DB: {url}"
    engine = create_async_engine(url, poolclass=NullPool)
    # Test schema is created via Base.metadata.create_all for speed.
    # DELIBERATE TRADE-OFF: tests do NOT exercise migration DDL (Alembic-emitted
    # named ENUM types + named index/constraint identifiers may differ from what
    # create_all generates). Migration correctness is verified by Plan 05 Task 3
    # (the checkpoint:human-verify step + the autogenerate noop_check). Tests
    # must NOT depend on Alembic-only names — assert on enum VALUES, not on
    # named-type identifiers (the value 'pending' is portable; the type name
    # 'orderstatus' may not be).
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(loop_scope="session")
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Per-test transactional session. TRUNCATE between tests for isolation."""
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    async with sessionmaker() as s:
        # Wipe between tests (cheaper than savepoint dance for ~5 tables)
        await s.execute(text(
            "TRUNCATE TABLE returns, order_items, orders, customers, products "
            "RESTART IDENTITY CASCADE"
        ))
        await s.commit()
        yield s


@pytest_asyncio.fixture(loop_scope="session")
async def client(engine: AsyncEngine) -> AsyncIterator[AsyncClient]:
    """In-process async HTTP client wired to the test engine."""
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    app.state.engine = engine
    app.state.sessionmaker = sessionmaker
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
