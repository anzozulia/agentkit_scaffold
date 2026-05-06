"""Subagent tool registration tests — covers AI-03 (least-privilege per agent).

Populated in plan 05-04 (Wave 2). Phase 7.3:
- OrderLookupAgent's ``list_orders_for_customer`` is renamed to ``list_my_orders``.
- Cross-customer ``get_order`` calls return the canonical 404-shape (Discretion #2).

Asserts that each subagent's ``tools=[...]`` list contains the right tool
subset per D-13 — and crucially that mutating tools (``cancel_order``,
``create_return``) appear ONLY on the Returns specialist (Pitfall #10).
"""
from __future__ import annotations

import uuid

import httpx
import pytest

from app.agents.subagents.catalog import build_catalog_agent
from app.agents.subagents.order_lookup import build_order_agent
from app.agents.subagents.returns import build_returns_agent
from app.crm.client import CrmClient


def test_order_agent_tools_are_read_only_only() -> None:
    agent = build_order_agent(model="gpt-5.4-mini", instructions="...")
    tool_names = {t.name for t in agent.tools}
    assert tool_names == {
        "get_order_status",
        "list_my_orders",  # Phase 7.3 — renamed from list_orders_for_customer
        "get_order_tracking",
    }
    # Phase 7.3: the legacy name is fully gone.
    assert "list_orders_for_customer" not in tool_names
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


@pytest.mark.asyncio
async def test_get_order_returns_404_shape_on_owner_mismatch() -> None:
    """Phase 7.3 D-Discretion #2: cross-customer order access returns the
    canonical 404-shape (existence-leak prevention)."""
    bound_customer_id = uuid.UUID("11111111-1111-1111-1111-111111111111")
    other_customer_id = uuid.UUID("22222222-2222-2222-2222-222222222222")
    order_id = uuid.uuid4()

    async def _handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={
            "id": str(order_id),
            "customer_id": str(other_customer_id),
            "customer_name": "Other",
            "customer_email": "other@example.com",
            "status": "pending",
            "total_cents": 1000,
            "placed_at": "2026-05-06T00:00:00Z",
            "items": [],
        })

    transport = httpx.MockTransport(_handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://crm") as http:
        client = CrmClient(http)
        result = await client.get_order(
            order_id,
            expected_customer_id=bound_customer_id,
        )
    assert result == {"error": "order_not_found", "message": "Order not found"}
