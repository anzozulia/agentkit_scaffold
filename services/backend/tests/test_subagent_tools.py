"""Subagent tool registration tests — covers AI-03 (least-privilege per agent).

Populated in plan 05-04 (Wave 2).

Asserts that each subagent's ``tools=[...]`` list contains the right tool
subset per D-13 — and crucially that mutating tools (``cancel_order``,
``create_return``) appear ONLY on the Returns specialist (Pitfall #10).
"""
from __future__ import annotations

from app.agents.subagents.catalog import build_catalog_agent
from app.agents.subagents.order_lookup import build_order_agent
from app.agents.subagents.returns import build_returns_agent


def test_order_agent_tools_are_read_only_only() -> None:
    agent = build_order_agent(model="gpt-5.4-mini", instructions="...")
    tool_names = {t.name for t in agent.tools}
    assert tool_names == {
        "get_order_status",
        "list_orders_for_customer",
        "get_order_tracking",
    }
    # Pitfall #10: NO mutating tools on Order Lookup
    assert "cancel_order" not in tool_names
    assert "create_return" not in tool_names


def test_returns_agent_owns_the_only_mutating_tools() -> None:
    agent = build_returns_agent(model="gpt-5.4-mini", instructions="...")
    tool_names = {t.name for t in agent.tools}
    assert tool_names == {"cancel_order", "create_return", "get_return_status"}


def test_catalog_agent_is_read_only() -> None:
    agent = build_catalog_agent(model="gpt-5.4-mini", instructions="...")
    tool_names = {t.name for t in agent.tools}
    assert tool_names == {"search_products", "get_product", "check_availability"}
    assert "cancel_order" not in tool_names
