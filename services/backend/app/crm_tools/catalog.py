"""Catalog specialist tools (D-13; AI-03; Phase 7.3 spec change). Read-only.

Pitfall #5 + AI-04: tool input strictness is enforced by
``function_tool(strict_mode=True)`` (the SDK default), which calls
``ensure_strict_json_schema`` and sets ``additionalProperties: False`` on
every generated JSON schema. Verified by ``tests/test_tool_schemas.py`` — the
unit-level guard for the "no Dict[str, Any], no bare list, no Optional[Union]"
contract. (WR-03: a previous Pydantic input-model class layer was dead code;
the ``function_tool`` decorator derives the schema from the function
signature, not from auxiliary classes.)

Phase 7.3:
- ``search_products`` drops the ``q`` parameter (D-08); the agent does its
  own free-text reasoning over the catalog.
- ``min_price_cents``/``max_price_cents`` renamed to ``min_price``/``max_price``
  (D-11 — the seed is integer UAH, not cents).
- The CRM enforces a 1000-item cap (D-09) and returns a truncation envelope
  (D-10) which this tool passes through.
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
    the JSON output (structural integrity). WR-06: the 500-char cap is a
    log-noise / payload-size bound, NOT prompt-injection mitigation —
    exception text from CRM is still attacker-influenceable. See
    app/crm_tools/order.py::_failure for the full rationale."""
    return json.dumps({
        "error": "tool_error",
        "message": f"{type(exc).__name__}: {exc!s}"[:500],
    })


@function_tool(failure_error_function=_failure)
async def search_products(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    in_stock: bool | None = None,
    min_price: int | None = None,
    max_price: int | None = None,
    limit: int = 20,
    offset: int = 0,
) -> dict[str, Any]:
    """Fetch products from the catalog. Use structured filters; if you need
    free-text reasoning, fetch the catalog and reason over names/descriptions
    yourself (do NOT pass a search query — that parameter no longer exists).

    Returns a truncation envelope ``{items, total, truncated, hint}``.

    For broad catalog questions (e.g. 'what do you have', category overviews),
    pass ``limit=1000`` and reason over the full returned list locally — the
    catalog fits in modern context windows."""
    return await ctx.context.request_context.crm.search_products(
        in_stock=in_stock,
        min_price=min_price,
        max_price=max_price,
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
