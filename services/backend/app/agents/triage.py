"""Triage agent factory (AI-01 + AI-02).

One-way topology: ``handoffs=[order, catalog, returns]``. NO subagent has
triage in its handoffs list — Pitfall #12 + AI-02. Verified by
``tests/test_agent_factory.py::test_one_way_topology``.
"""
from __future__ import annotations

from agents import Agent
from chatkit.agents import AgentContext

from app.chatkit.context import AgentKitContext


def build_triage_agent(
    model: str,
    instructions: str,
    *,
    order: Agent[AgentContext[AgentKitContext]],
    catalog: Agent[AgentContext[AgentKitContext]],
    returns: Agent[AgentContext[AgentKitContext]],
) -> Agent[AgentContext[AgentKitContext]]:
    """Build the front-line TriageAgent that routes to the 3 specialists."""
    return Agent[AgentContext[AgentKitContext]](
        name="TriageAgent",
        model=model,
        instructions=instructions,
        handoffs=[order, catalog, returns],   # NATIVE Agents SDK handoff list
        tools=[],                              # triage has NO tools — only routes
    )
