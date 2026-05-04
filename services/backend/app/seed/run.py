"""Backend seed CLI — invoked by `make seed-admin` / `make seed-agents` via
`python -m app.seed.run <subcommand>`.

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

D-22 (Phase 5): idempotent agents upsert by AgentConfig.key — every invocation
either INSERTs (key missing) or UPDATEs (existing) the 4 default agent_configs
rows. Re-running `make seed-agents` keeps the row count at 4 with stable IDs
(UPDATE not INSERT), so admin edits stay attached to the same row through
re-seeding.

Subcommand dispatch: argv[1] must be 'admin' or 'agents'. Unknown values
raise SystemExit so typos surface immediately (operator sees the failure).

Security: this module NEVER logs the plaintext password or the argon2 hash.
The only admin log line is `[seed-admin] {action}: {email}`. The agents log
lines are `[seed-agents] {action}: {key}` — no model IDs or instructions.
"""
from __future__ import annotations

import asyncio
import sys

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.seed.admin import upsert_admin
from app.settings import settings


async def main() -> None:
    """Subcommand dispatcher.

    Phase 3 added `admin`; Phase 5 (plan 05-04) added `agents`. Unknown
    subcommand raises SystemExit so a typo doesn't silently no-op (operator
    sees the failure and fixes the command).
    """
    if len(sys.argv) < 2:
        raise SystemExit(
            "Usage: python -m app.seed.run <subcommand>; "
            "valid subcommands: admin, agents",
        )
    subcommand = sys.argv[1]
    if subcommand == "admin":
        await _run_admin()
    elif subcommand == "agents":
        await _run_agents()
    else:
        raise SystemExit(
            f"Unknown subcommand: {subcommand!r}. "
            f"Valid subcommands: admin, agents.",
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


if __name__ == "__main__":
    asyncio.run(main())
