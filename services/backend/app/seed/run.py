"""Backend seed CLI — invoked by `make seed-admin` / `make seed-agents` /
`make wipe-agents` via `python -m app.seed.run <subcommand>`.

D-01: This is the ONLY entry point that provisions the bootstrap admin user
or the default agent_configs rows. The FastAPI lifespan (Plan 08 main.py)
does NOT auto-seed. This module builds its own engine + async_sessionmaker
(mirrors the CRM seed module shape), so it does NOT depend on FastAPI
lifespan-shared sessionmakers.

D-02: idempotent admin upsert by ADMIN_EMAIL — every invocation re-hashes the
password from .env with argon2-cffi and either INSERTs (no row matches the
email) or UPDATEs the existing row's password_hash. Re-running
`make seed-admin` keeps the row count at 1 while rotating the hash on every
call.

D-22 (Phase 5 + Quick-260517-i8g): idempotent agents upsert by
AgentConfig.key — every invocation either INSERTs (key missing) or UPDATEs
(existing) the seeded rows. Quick-260517-i8g flipped the seed shape to a
single Ukrainian mono row (key='triage', display_name='Підтримка'); commercial
forks restoring the multi-agent graph just extend the seeds list and re-run.

Quick-260517-i8g (D-2 cutover): `wipe-agents` DELETEs stale
{'order','catalog','returns'} rows so operators upgrading from a previously-
seeded 4-row DB to the mono 1-row demo don't have to drop into psql. Run
`make wipe-agents && make seed-agents` to cut over cleanly.

Subcommand dispatch: argv[1] must be one of 'admin', 'agents', 'wipe-agents'.
Unknown values raise SystemExit so typos surface immediately (operator sees
the failure).

Security: this module NEVER logs the plaintext password or the argon2 hash.
The only admin log line is `[seed-admin] {action}: {email}`. The agents log
lines are `[seed-agents] {action}: {key}` — no model IDs or instructions.
The wipe-agents log line is `[wipe-agents] deleted {N} stale subagent rows`.
"""
from __future__ import annotations

import asyncio
import sys

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.seed.admin import upsert_admin
from app.settings import settings


async def main() -> None:
    """Subcommand dispatcher.

    Phase 3 added `admin`; Phase 5 (plan 05-04) added `agents`;
    Quick-260517-i8g added `wipe-agents` for the mono-demo cutover. Unknown
    subcommand raises SystemExit so a typo doesn't silently no-op (operator
    sees the failure and fixes the command).
    """
    if len(sys.argv) < 2:
        raise SystemExit(
            "Usage: python -m app.seed.run <subcommand>; "
            "valid subcommands: admin, agents, wipe-agents",
        )
    subcommand = sys.argv[1]
    if subcommand == "admin":
        await _run_admin()
    elif subcommand == "agents":
        await _run_agents()
    elif subcommand == "wipe-agents":
        await _run_wipe_agents()
    elif subcommand == "conversations":
        await _run_conversations()
    else:
        raise SystemExit(
            f"Unknown subcommand: {subcommand!r}. "
            f"Valid subcommands: admin, agents, wipe-agents, conversations.",
        )


async def _run_admin() -> None:
    """Build engine + session, dispatch to upsert_admin, commit, dispose engine."""
    print("[seed-admin] starting upsert (D-02)")
    engine = create_async_engine(str(settings.backend_database_url))
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with sessionmaker() as session:
            await upsert_admin(session, settings)
            await session.commit()
    finally:
        # Best-effort dispose — mirrors the WR-08 mitigation in the CRM main module
        # (a dispose failure should not mask the seed result).
        try:
            await engine.dispose()
        except Exception as exc:  # noqa: BLE001
            print(f"[seed-admin] warning: engine.dispose() failed: {exc!r}")
    print("[seed-admin] complete")


async def _run_agents() -> None:
    """Build engine + session, dispatch to upsert_agents, commit, dispose engine.

    Mirrors :func:`_run_admin` shape (Phase 3 D-01/D-02). D-22 idempotent —
    re-runs UPDATE existing rows by ``key`` instead of duplicating.

    The ``upsert_agents`` import is intentionally LOCAL (inside the function)
    to avoid any future import-cycle risk if ``app.agents`` later imports
    anything from ``app.seed``. ``_run_admin`` keeps the module-top import
    style because there's no cycle risk there; the conservative local import
    here is symmetric with that posture.
    """
    print("[seed-agents] starting upsert (D-22)")
    engine = create_async_engine(str(settings.backend_database_url))
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with sessionmaker() as session:
            from app.agents.seed import upsert_agents

            await upsert_agents(session)
            await session.commit()
    finally:
        try:
            await engine.dispose()
        except Exception as exc:  # noqa: BLE001
            print(f"[seed-agents] warning: engine.dispose() failed: {exc!r}")
    print("[seed-agents] complete")


async def _run_wipe_agents() -> None:
    """DELETE stale subagent rows (key in {'order','catalog','returns'}) under
    SINGLE_TENANT_ORG_ID. Idempotent: re-running keeps the agent_configs table
    at exactly the rows that survive (i.e. 'triage' if present).

    Use case (quick-260517-i8g): operator previously ran `make seed-agents`
    when the seed shipped 4 rows; this plan flipped the seed to 1 row. The
    leftover 3 rows would still satisfy AgentRepo's multi-agent branch and
    the mono demo would never activate. This subcommand clears them.

    Mirrors :func:`_run_admin` / :func:`_run_agents` engine + session
    lifecycle (best-effort engine.dispose() in a finally block so a dispose
    failure doesn't mask the wipe result).
    """
    print("[wipe-agents] starting delete (quick-260517-i8g)")
    engine = create_async_engine(str(settings.backend_database_url))
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with sessionmaker() as session:
            from sqlalchemy import CursorResult, delete

            from app.persistence.base import SINGLE_TENANT_ORG_ID
            from app.persistence.models.agent_config import AgentConfig

            stmt = delete(AgentConfig).where(
                AgentConfig.key.in_(["order", "catalog", "returns"]),
                AgentConfig.org_id == SINGLE_TENANT_ORG_ID,
            )
            # ``session.execute(delete(...))`` returns ``CursorResult`` at
            # runtime (the type stub returns the broader ``Result`` so mypy
            # cannot see ``.rowcount`` without the narrow). The runtime
            # ``isinstance`` is a real guard, not a type-only assertion —
            # if the SQLAlchemy backend ever stops returning a CursorResult
            # for bulk DML, the print line below would silently lose the
            # row count and operators wouldn't know how many rows the wipe
            # removed.
            result = await session.execute(stmt)
            assert isinstance(result, CursorResult), (
                "expected CursorResult from session.execute(delete(...))"
            )
            await session.commit()
            print(
                f"[wipe-agents] deleted {result.rowcount} stale subagent rows",
            )
    finally:
        try:
            await engine.dispose()
        except Exception as exc:  # noqa: BLE001
            print(f"[wipe-agents] warning: engine.dispose() failed: {exc!r}")
    print("[wipe-agents] complete")


async def _run_conversations() -> None:
    """Build engine + session, dispatch to ``upsert_demo_conversations``, commit,
    dispose engine.

    Mirrors :func:`_run_admin` shape. Phase 8 POL-01 + POL-02: idempotent
    delete-then-recreate of 55 demo conversations through the MOCK_LLM=1
    pipeline so PersistRunHooks writes normalised Turn + ToolCall rows.

    The ``upsert_demo_conversations`` import is intentionally LOCAL (inside
    the function) to avoid any future import-cycle risk if ``app.seed`` is
    later imported by ``app.mock_llm`` or ``app.agents`` — mirrors the same
    posture as :func:`_run_agents`.

    Requires MOCK_LLM=1 in the process env at invocation; the chatkit/server
    swap doesn't apply here (we drive ``mock_run_streamed`` directly inside
    ``upsert_demo_conversations``), but the BEND-08 production-refusal guard
    in app/settings.py reads ``settings.mock_llm`` and refuses to start the
    process when ENVIRONMENT=production AND MOCK_LLM=1 — keeping a stray
    `make seed-conversations` from materialising fake conversation data into
    a production database.
    """
    print("[seed-conversations] starting upsert (POL-01 + POL-02)")
    engine = create_async_engine(str(settings.backend_database_url))
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with sessionmaker() as session:
            from app.seed.conversations import upsert_demo_conversations

            await upsert_demo_conversations(session)
            await session.commit()
    finally:
        try:
            await engine.dispose()
        except Exception as exc:  # noqa: BLE001
            print(f"[seed-conversations] warning: engine.dispose() failed: {exc!r}")
    print("[seed-conversations] complete")


if __name__ == "__main__":
    asyncio.run(main())
