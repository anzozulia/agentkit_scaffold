"""Alembic env.py — Pitfall #9 mitigated.

Mitigations applied (in order of appearance below):
1. Explicit model imports via app.persistence.models import → target_metadata.tables non-empty
2. assert len(target_metadata.tables) > 0 — fails LOUDLY if autogenerate finds no models
3. NullPool — Alembic's connection does not collide with the test pool
4. URL escape: we set sqlalchemy.url AT RUNTIME via config.set_main_option, but BEFORE
   that we %-escape the URL string for ConfigParser interpolation safety.
"""
# ruff: noqa: I001
# Imports are intentionally NOT sorted — the model-import block is grouped with
# its Mitigation #1 comment so the recipe stays auditable. See PITFALLS #9.
from __future__ import annotations

import asyncio
import os
from logging.config import fileConfig

from sqlalchemy import Connection, pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

# --- Mitigation #1: explicit model imports (autogenerate sees ALL models) ---
# This single import block triggers app/persistence/models/__init__.py which re-exports
# every model module. Removing any of these imports means autogenerate produces empty
# migrations silently.
from app.persistence.base import Base  # noqa: E402,F401
from app.persistence.models import (  # noqa: E402,F401
    admin_user,
    agent_config,
    chatkit_attachment,
    chatkit_item,
    chatkit_thread,
    conversation,
    run_item,           # Phase 7.4 D-12 — WR-07 fix: keep explicit-import block in lockstep
    tool_call,
    turn,
)

target_metadata = Base.metadata

# --- Mitigation #2: assert non-empty (fails loudly on misconfiguration) ---
assert len(target_metadata.tables) > 0, (
    "alembic/env.py: target_metadata.tables is empty. "
    "This means autogenerate will produce empty migrations. "
    "Check that app/persistence/models/__init__.py imports every model module."
)

# Standard Alembic config object (reads alembic.ini)
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# --- Mitigation #4: URL %-escape for ConfigParser safety ---
# Reading from env directly (NOT via .ini interpolation) sidesteps the
# ConfigParser `%` interpolation gotcha. We still %%-escape before
# set_main_option so that any code path that round-trips through
# config.get_main_option() works correctly even with `%` in the password.
raw_url = os.environ["BACKEND_DATABASE_URL"]  # KeyError if missing — explicit failure
escaped_url = raw_url.replace('%', '%%')
config.set_main_option("sqlalchemy.url", escaped_url)


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,           # detect column TYPE changes (default since 1.12)
        compare_server_default=True, # detect server_default changes
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    # --- Mitigation #3: NullPool — no contention with test pool / app pool ---
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    asyncio.run(run_async_migrations())


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (generate SQL without DB connection)."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
