"""Seed-agents tests — covers AI-08, AI-10, D-22 idempotency.

Populated in plan 05-04 (Wave 2). Mirrors ``test_seed_admin.py`` shape.
"""
from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.constants import (
    ANTI_HALLUC_SUBAGENT,
    ANTI_HALLUC_TRIAGE,
    IDENTITY_BINDING_DIRECTIVE,
)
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
async def test_every_agent_starts_with_identity_binding_directive(
    session: AsyncSession,
) -> None:
    """Phase 7.3 D-12: IDENTITY_BINDING_DIRECTIVE is the first paragraph
    of every seeded agent's instructions.

    Reads from a live ``upsert_agents(session)`` invocation per the plan-spec
    drift guard — never from a hard-coded copy of the prompts."""
    await upsert_agents(session)
    await session.commit()

    rows = (await session.execute(select(AgentConfig))).scalars().all()
    assert len(rows) == 4, f"expected 4 agents seeded; got {len(rows)}"
    for row in rows:
        assert row.instructions.startswith(IDENTITY_BINDING_DIRECTIVE), (
            f"Agent {row.key!r} prompt does not start with IDENTITY_BINDING_DIRECTIVE; "
            f"first 80 chars: {row.instructions[:80]!r}"
        )


@pytest.mark.asyncio
async def test_catalog_instructions_use_structured_filter_wording(
    session: AsyncSession,
) -> None:
    """Phase 7.3 D-13: Catalog agent guidance switched from free-text to
    structured filters. Drift-guard reads from live agent_configs row."""
    await upsert_agents(session)
    await session.commit()
    catalog = (await session.execute(
        select(AgentConfig).where(AgentConfig.key == "catalog"),
    )).scalar_one()
    text = catalog.instructions.lower()
    # Locked phrases from D-13.
    assert "do not pass a search query" in text, (
        "Catalog instructions missing locked D-13 phrase 'do NOT pass a search query'"
    )
    assert "in_stock, min_price, max_price" in text, (
        "Catalog instructions missing locked D-13 phrase 'in_stock, min_price, max_price'"
    )
    # Excised wording.
    assert "free-text query" not in text, (
        "Catalog instructions still contain excised wording 'free-text query'"
    )
    assert "user's free-text query" not in text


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
