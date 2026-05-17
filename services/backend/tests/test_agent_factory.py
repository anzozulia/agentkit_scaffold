"""AgentFactory tests — covers AI-01, AI-02, AI-05 + Quick-260517-i8g mono path.

Populated in plan 05-04 (Wave 2). Quick-260517-i8g (Task 2) added the mono
path test + flipped the 3 pre-existing multi-agent tests onto an inline
4-row seed helper because ``upsert_agents`` now seeds exactly 1 row.
"""
from __future__ import annotations

import pytest
from agents import Agent
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.constants import DEFAULT_SUBAGENT_MODEL, DEFAULT_TRIAGE_MODEL
from app.agents.factory import AgentFactory
from app.agents.seed import upsert_agents
from app.persistence.models.agent_config import AgentConfig


async def _seed_multi_agent_rows(session: AsyncSession) -> None:
    """Quick-260517-i8g lockstep: inline helper that seeds the 4 multi-agent
    rows the pre-existing topology tests rely on.

    ``upsert_agents`` now seeds only 1 row (the Ukrainian mono ``triage``),
    so the multi-agent tests below build their fixture state directly here.
    ``display_name`` matches the original Phase 5 values; models use the
    same ``DEFAULT_*_MODEL`` constants the seed used historically so any
    model-equality assertion (e.g. ``test_factory_reads_db_each_call``)
    still holds.

    Caller commits.
    """
    rows = [
        ("triage",  "Triage",       DEFAULT_TRIAGE_MODEL,   "multi-agent-fixture"),
        ("order",   "Order Lookup", DEFAULT_SUBAGENT_MODEL, "multi-agent-fixture"),
        ("catalog", "Catalog",      DEFAULT_SUBAGENT_MODEL, "multi-agent-fixture"),
        ("returns", "Returns",      DEFAULT_SUBAGENT_MODEL, "multi-agent-fixture"),
    ]
    for key, display_name, model, instructions in rows:
        session.add(
            AgentConfig(
                key=key,
                display_name=display_name,
                model=model,
                instructions=instructions,
            ),
        )


@pytest.mark.asyncio
async def test_build_triage_returns_agent_with_3_handoffs(
    session: AsyncSession,
) -> None:
    """AI-01 + AI-02: Triage has exactly 3 native Agents-SDK handoff entries."""
    await _seed_multi_agent_rows(session)
    await session.commit()
    triage = await AgentFactory(session).build_triage()
    assert isinstance(triage, Agent)
    assert triage.name == "TriageAgent"
    handoff_names = {h.name for h in triage.handoffs}
    assert handoff_names == {"OrderLookupAgent", "CatalogAgent", "ReturnsAgent"}


@pytest.mark.asyncio
async def test_one_way_topology(session: AsyncSession) -> None:
    """AI-02: specialists do NOT carry handoffs back to Triage (one-way only)."""
    await _seed_multi_agent_rows(session)
    await session.commit()
    triage = await AgentFactory(session).build_triage()
    for sub in triage.handoffs:
        assert sub.handoffs == [], (
            f"{sub.name} has unexpected handoffs (one-way violation): {sub.handoffs}"
        )


@pytest.mark.asyncio
async def test_factory_reads_db_each_call(session: AsyncSession) -> None:
    """AI-05 SC3: admin edit to ``agent_configs`` is visible on the next factory build."""
    await _seed_multi_agent_rows(session)
    await session.commit()
    triage_v1 = await AgentFactory(session).build_triage()
    initial_model = triage_v1.model

    cfg = (
        await session.execute(
            select(AgentConfig).where(AgentConfig.key == "triage"),
        )
    ).scalar_one()
    cfg.model = "gpt-5.4-mini"
    await session.commit()

    triage_v2 = await AgentFactory(session).build_triage()
    assert triage_v2.model == "gpt-5.4-mini"
    assert triage_v2.model != initial_model


@pytest.mark.asyncio
async def test_build_triage_returns_mono_when_only_triage_seeded(
    session: AsyncSession,
) -> None:
    """Quick-260517-i8g: factory returns a mono SupportAgent when only the
    triage row is seeded (Ukrainian demo posture).

    Quick-260517-k7a: tool count grew from 9 to 11 (added place_order +
    get_my_customer_info).
    """
    await upsert_agents(session)  # seeds exactly 1 row now (triage / Підтримка)
    await session.commit()
    agent = await AgentFactory(session).build_triage()
    assert isinstance(agent, Agent)
    assert agent.name == "SupportAgent"
    assert len(agent.tools) == 11
    assert agent.handoffs == []
    tool_names = {t.name for t in agent.tools}
    assert "place_order" in tool_names, (
        f"place_order tool missing; got {sorted(tool_names)}"
    )
    assert "get_my_customer_info" in tool_names, (
        f"get_my_customer_info tool missing; got {sorted(tool_names)}"
    )
