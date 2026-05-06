"""Order Lookup specialist factory (D-13 read-only; AI-01).

Phase 7.3: ``list_orders_for_customer`` was renamed to ``list_my_orders``
(zero-arg; identity bound implicitly via ``ctx``).
"""
from __future__ import annotations

from agents import Agent
from chatkit.agents import AgentContext

from app.chatkit.context import AgentKitContext
from app.crm_tools.order import (
    get_order_status,
    get_order_tracking,
    list_my_orders,    # Phase 7.3 — was list_orders_for_customer
)


def build_order_agent(
    model: str,
    instructions: str,
) -> Agent[AgentContext[AgentKitContext]]:
    """Build an OrderLookupAgent.

    Caller-provided ``model`` + ``instructions`` come from
    ``app/agents/factory.py`` reading the live ``agent_configs`` row.

    ``handoff_description`` is locked here (D-01 declarative routing per
    CONTEXT.md); admin Phase 7 AGNT-03 edits the ``instructions`` field, not
    this string.

    Phase 7.3: ``list_orders_for_customer`` was renamed to ``list_my_orders``
    (no args; reads ``ctx.context.request_context.customer_id``).
    """
    return Agent[AgentContext[AgentKitContext]](
        name="OrderLookupAgent",
        handoff_description=(
            "Use for order status, tracking, listing the user's orders."
        ),
        model=model,
        instructions=instructions,
        tools=[get_order_status, list_my_orders, get_order_tracking],
        # NO mutating tools — Pitfall #10 least-privilege.
    )
