"""AgentRepo — single-SELECT-for-all-4-rows repo (D-17).

Per-request, no caching. Mirrors the Phase 3 admin/auth single-SELECT idiom
(``app/api/admin/auth.py``). Filters by ``org_id`` (ADR 0001).
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.agent_config import AgentConfig


class AgentRepo:
    """Single-SELECT repo for the 4 ``agent_configs`` rows."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_all_by_key(self) -> dict[str, AgentConfig]:
        """Single SELECT — returns ``dict[key, AgentConfig]`` for the 4 rows.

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
        # run.
        missing = {"triage", "order", "catalog", "returns"} - cfgs.keys()
        if missing:
            raise RuntimeError(
                f"agent_configs missing keys {sorted(missing)}; "
                "run `make seed-agents` to populate.",
            )
        return cfgs
