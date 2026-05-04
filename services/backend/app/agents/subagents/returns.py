"""Returns specialist factory (D-13; AI-01).

The ONLY agent with mutating tools (Pitfall #10): ``cancel_order`` +
``create_return``. Policy text (D-02 30-day window) lives in ``instructions``
(admin-editable in Phase 7 AGNT-03). The anti-halluc directive (D-03) is also
part of the seeded ``instructions`` body — see ``app/agents/seed.py``.
"""
from __future__ import annotations

from agents import Agent
from chatkit.agents import AgentContext

from app.chatkit.context import AgentKitContext
from app.crm_tools.returns import (
    cancel_order,
    create_return,
    get_return_status,
)


def build_returns_agent(
    model: str,
    instructions: str,
) -> Agent[AgentContext[AgentKitContext]]:
    """Build a ReturnsAgent — the only specialist allowed mutating tools."""
    return Agent[AgentContext[AgentKitContext]](
        name="ReturnsAgent",
        handoff_description=(
            "Use for cancellations, return requests, return-status lookups, "
            "and policy questions."
        ),
        model=model,
        instructions=instructions,
        tools=[cancel_order, create_return, get_return_status],
    )
