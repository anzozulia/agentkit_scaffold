"""Seed-agents tests — covers AI-08, AI-10, D-22 idempotency.

Populated in plan 05-04 (Wave 2). Mirrors ``test_seed_admin.py`` shape.
"""
from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.constants import ANTI_HALLUC_SUBAGENT, ANTI_HALLUC_TRIAGE
from app.agents.seed import upsert_agents
from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.agent_config import AgentConfig


@pytest.mark.asyncio
async def test_default_models(session: AsyncSession) -> None:
    """AI-10: triage=``gpt-5.4`` flagship; subagents=``gpt-5.4-mini``."""
    await upsert_agents(session)
    await session.commit()
    rows = {
        r.key: r
        for r in (await session.execute(select(AgentConfig))).scalars().all()
    }
    assert rows["triage"].model == "gpt-5.4"
    assert rows["order"].model == "gpt-5.4-mini"
    assert rows["catalog"].model == "gpt-5.4-mini"
    assert rows["returns"].model == "gpt-5.4-mini"
    # ADR 0001
    for row in rows.values():
        assert row.org_id == SINGLE_TENANT_ORG_ID


@pytest.mark.asyncio
async def test_subagent_instructions_have_anti_halluc(session: AsyncSession) -> None:
    """AI-08: every subagent's seeded instructions contain the D-03 directive."""
    await upsert_agents(session)
    await session.commit()
    rows = {
        r.key: r
        for r in (await session.execute(select(AgentConfig))).scalars().all()
    }
    for key in ("order", "catalog", "returns"):
        assert ANTI_HALLUC_SUBAGENT in rows[key].instructions, (
            f"{key} missing anti-halluc directive"
        )
    assert ANTI_HALLUC_TRIAGE in rows["triage"].instructions


@pytest.mark.asyncio
async def test_upsert_agents_is_idempotent(session: AsyncSession) -> None:
    """D-22: re-running ``upsert_agents`` keeps row count at 4; ids stable."""
    await upsert_agents(session)
    await session.commit()
    rows_first = (
        await session.execute(select(AgentConfig))
    ).scalars().all()
    assert len(rows_first) == 4
    ids_first = {r.key: r.id for r in rows_first}

    await upsert_agents(session)
    await session.commit()
    rows_second = (
        await session.execute(select(AgentConfig))
    ).scalars().all()
    assert len(rows_second) == 4
    ids_second = {r.key: r.id for r in rows_second}
    assert ids_first == ids_second, (
        "ids changed on re-seed (would be INSERT, not UPDATE)"
    )
