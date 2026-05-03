"""Backend seed CLI — invoked by `make seed-admin` via `python -m app.seed.run admin`.

D-01: This is the ONLY entry point that provisions the bootstrap admin user.
The FastAPI lifespan (Plan 08 main.py) does NOT auto-seed. This module builds
its own engine + async_sessionmaker (mirrors the CRM seed module shape), so
it does NOT depend on FastAPI lifespan-shared sessionmakers.

D-02: idempotent upsert by ADMIN_EMAIL — every invocation re-hashes the password
from .env with argon2-cffi and either INSERTs (no row matches the email) or
UPDATEs the existing row's password_hash. Re-running `make seed-admin` keeps
the row count at 1 while rotating the hash on every call.

Subcommand dispatch: argv[1] must be 'admin' (only valid value in Phase 3).
Future-extensible for v2: e.g. `python -m app.seed.run agent_configs` will land
in Phase 5 when AI-05 needs to seed default AgentConfig rows.

Security: this module NEVER logs the plaintext password or the argon2 hash.
The only log line is `[seed-admin] {action}: {email}` (action ∈ inserted, updated).
"""
from __future__ import annotations

import asyncio
import sys

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.seed.admin import upsert_admin
from app.settings import settings


async def main() -> None:
    """Subcommand dispatcher.

    Phase 3 supports only `admin`. Unknown subcommand raises SystemExit so a
    typo doesn't silently no-op (operator sees the failure and fixes the command).
    """
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python -m app.seed.run <subcommand>; valid subcommands: admin")
    subcommand = sys.argv[1]
    if subcommand == "admin":
        await _run_admin()
    else:
        raise SystemExit(
            f"Unknown subcommand: {subcommand!r}. Valid subcommands: admin. "
            f"v2/Phase 5 may add more (e.g. agent_configs)."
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


if __name__ == "__main__":
    asyncio.run(main())
