"""AgentRepo — single-SELECT-for-all-4-rows repo (D-17).

Per-request, no caching. Mirrors the Phase 3 admin/auth single-SELECT idiom
(``app/api/admin/auth.py``). Filters by ``org_id`` (ADR 0001).

Phase 6 (Plan 06-04, D-49) extends this class IN PLACE with three new admin-
facing methods (``list_all`` / ``get_by_key`` / ``update_by_key``) — researcher
recommended in-place extension over moving the file under ``app/persistence/repos/``
to avoid Phase 5 churn. The Phase 5 method (``get_all_by_key``) is preserved
verbatim; the new methods coexist on the same class and share the same
``_db`` + org_id filter discipline.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.agent_config import AgentConfig


class AgentRepo:
    """Single-SELECT repo for the 4 ``agent_configs`` rows."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_all_by_key(self) -> dict[str, AgentConfig]:
        """Returns ``dict[key, AgentConfig]`` for whatever rows are present.

        Quick-260517-i8g relaxed contract: only ``triage`` is required —
        ``order``/``catalog``/``returns`` may be absent (mono-agent demo).
        The factory branches mono vs multi based on which keys are present;
        absence of ``triage`` always fails loudly because every code path
        through the factory needs at least one agent definition.

        AI-05 SC3: no caching across requests. Each call hits the DB.
        """
        stmt = select(AgentConfig).where(
            AgentConfig.org_id == SINGLE_TENANT_ORG_ID,
        )
        result = await self._db.execute(stmt)
        rows = result.scalars().all()
        cfgs = {row.key: row for row in rows}
        # Defensive: factory KeyError otherwise. Per PATTERNS §"app/agents/repo.py
        # Differences from analog" — fail loudly if `make seed-agents` was never
        # run. Quick-260517-i8g D-2(a): the mono demo only requires the
        # ``triage`` row, so the missing-key check narrows to that single key.
        if "triage" not in cfgs:
            raise RuntimeError(
                "agent_configs missing required key 'triage'; "
                "run `make seed-agents` to populate.",
            )
        return cfgs

    # ------------------------------------------------------------------------
    # Phase 6 Plan 06-04 — admin REST surface (REST-03 + REST-04 / D-41..D-44).
    # ------------------------------------------------------------------------

    async def list_all(self) -> list[AgentConfig]:
        """All agent_configs rows sorted by key (D-43). Returns empty list if unseeded.

        Differs from get_all_by_key (which raises RuntimeError on missing keys) —
        list_all is graceful: GET /agents returns [] before make seed-agents runs.
        """
        stmt = (
            select(AgentConfig)
            .where(AgentConfig.org_id == SINGLE_TENANT_ORG_ID)
            .order_by(AgentConfig.key.asc())
        )
        return list((await self._db.execute(stmt)).scalars().all())

    async def get_by_key(self, key: str) -> AgentConfig | None:
        """Single row by natural string key (D-41).

        Returns None when the key doesn't exist OR org_id mismatch (ADR 0001).
        """
        stmt = select(AgentConfig).where(
            AgentConfig.key == key,
            AgentConfig.org_id == SINGLE_TENANT_ORG_ID,
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def update_by_key(
        self,
        key: str,
        *,
        model: str | None,
        instructions: str | None,
        admin_id: uuid.UUID,
    ) -> AgentConfig | None:
        """PATCH update — D-42. Returns the updated row OR None if key not found.

        Caller (handler) MUST validate `model` against app.state.available_models
        BEFORE invoking this method. The repo does NOT re-validate (D-42 puts
        validation at the handler boundary per researcher recommendation).

        Sets updated_at = now(UTC) and updated_by_admin_id = admin_id on every call.
        Caller commits via SessionDep async-gen finalizer (no commit here).
        """
        row = await self.get_by_key(key)
        if row is None:
            return None
        if model is not None:
            row.model = model
        if instructions is not None:
            row.instructions = instructions
        row.updated_at = datetime.now(UTC)
        row.updated_by_admin_id = admin_id
        return row
