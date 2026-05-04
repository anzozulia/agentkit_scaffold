"""Catalog specialist factory (D-13 read-only; AI-01)."""
from __future__ import annotations

from agents import Agent
from chatkit.agents import AgentContext

from app.chatkit.context import AgentKitContext
from app.crm_tools.catalog import (
    check_availability,
    get_product,
    search_products,
)


def build_catalog_agent(
    model: str,
    instructions: str,
) -> Agent[AgentContext[AgentKitContext]]:
    """Build a CatalogAgent — read-only product/catalog tools."""
    return Agent[AgentContext[AgentKitContext]](
        name="CatalogAgent",
        handoff_description=(
            "Use for product search, catalog browsing, availability lookups."
        ),
        model=model,
        instructions=instructions,
        tools=[search_products, get_product, check_availability],
    )
