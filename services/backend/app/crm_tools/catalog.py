"""Catalog specialist tools (D-13; AI-03). Read-only.

Pitfall #5 + AI-04: tool input strictness is enforced by
``function_tool(strict_mode=True)`` (the SDK default), which calls
``ensure_strict_json_schema`` and sets ``additionalProperties: False`` on
every generated JSON schema. Verified by ``tests/test_tool_schemas.py`` — the
unit-level guard for the "no Dict[str, Any], no bare list, no Optional[Union]"
contract. (WR-03: a previous Pydantic input-model class layer was dead code;
the ``function_tool`` decorator derives the schema from the function
signature, not from auxiliary classes.)
"""
from __future__ import annotations

import json
from typing import Any

from agents import RunContextWrapper, function_tool
from chatkit.agents import AgentContext

from app.chatkit.context import AgentKitContext


def _failure(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    exc: Exception,
) -> str:
    """BL-04: ``json.dumps`` so a quote/newline in ``str(exc)`` cannot corrupt
    the JSON output. See app/crm_tools/order.py::_failure for the full rationale."""
    return json.dumps({
        "error": "tool_error",
        "message": f"{type(exc).__name__}: {exc!s}"[:500],
    })


@function_tool(failure_error_function=_failure)
async def search_products(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    q: str | None = None,
    in_stock: bool | None = None,
    min_price_cents: int | None = None,
    max_price_cents: int | None = None,
    limit: int = 20,
    offset: int = 0,
) -> dict[str, Any]:
    """Search the product catalog by free-text query, stock status, and price range."""
    return await ctx.context.request_context.crm.search_products(
        q=q,
        in_stock=in_stock,
        min_price_cents=min_price_cents,
        max_price_cents=max_price_cents,
        limit=limit,
        offset=offset,
    )


@function_tool(failure_error_function=_failure)
async def get_product(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    slug: str,
) -> dict[str, Any]:
    """Fetch a single product by slug."""
    return await ctx.context.request_context.crm.get_product(slug)


@function_tool(failure_error_function=_failure)
async def check_availability(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    slug: str,
) -> dict[str, Any]:
    """Check whether a product is currently in stock."""
    return await ctx.context.request_context.crm.check_availability(slug)
