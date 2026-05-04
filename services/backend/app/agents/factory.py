"""AgentFactory — per-request agent graph rebuild (D-17 + AI-05).

Created per-request inside ``AgentKitServer.respond()`` (the swap point in
plan 05-08). NO process-level cache — admin edits via Phase 7 AGNT-03 take
effect on the very next user message (AI-05 SC3).

Cost: ~1.5ms per call (single SELECT + 4 ``Agent`` constructions).
"""
from __future__ import annotations

from agents import Agent
from chatkit.agents import AgentContext
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.repo import AgentRepo
from app.agents.subagents.catalog import build_catalog_agent
from app.agents.subagents.order_lookup import build_order_agent
from app.agents.subagents.returns import build_returns_agent
from app.agents.triage import build_triage_agent
from app.chatkit.context import AgentKitContext


class AgentFactory:
    """Single-SELECT agent-graph factory (AI-05 / D-17)."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def build_triage(self) -> Agent[AgentContext[AgentKitContext]]:
        """Read live ``agent_configs`` rows and build the 4-agent triage graph."""
        cfgs = await AgentRepo(self._db).get_all_by_key()
        order = build_order_agent(
            cfgs["order"].model, cfgs["order"].instructions,
        )
        catalog = build_catalog_agent(
            cfgs["catalog"].model, cfgs["catalog"].instructions,
        )
        returns = build_returns_agent(
            cfgs["returns"].model, cfgs["returns"].instructions,
        )
        return build_triage_agent(
            cfgs["triage"].model,
            cfgs["triage"].instructions,
            order=order,
            catalog=catalog,
            returns=returns,
        )
