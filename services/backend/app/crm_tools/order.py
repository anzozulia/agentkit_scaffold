"""Order Lookup specialist tools (D-13; AI-03; Phase 7.3 identity binding).

Read-only tool surface — Pitfall #10 mutator separation. NO ``cancel_order``,
NO ``create_return`` here; those live in ``returns.py`` (Returns specialist
only).

Each tool wraps a CrmClient method (D-15). On HTTP error, CrmClient returns
a ``{"error", "message"}`` dict; the LLM sees it and can apologise/recover.
PersistRunHooks (plan 05-05) captures the same in ``tool_calls.error``
(admin-only).

``failure_error_function`` ensures exceptions raised by the wrapper itself
surface to PersistRunHooks via ``on_tool_end``'s ``result`` parameter
(RESEARCH §"Hook fired on tool error / cancellation"). Without this hook,
the SDK silently produces empty-string results on tool exceptions.

Phase 7.3 changes:
- ``list_orders_for_customer(customer_name: str)`` → ``list_my_orders()``
  (no params; reads ``ctx.context.request_context.customer_id``).
- ``get_order_status`` and ``get_order_tracking`` signatures unchanged;
  bodies now pass ``expected_customer_id=ctx.context.request_context.customer_id``
  to the CrmClient method, which returns the 404-shape on owner mismatch.
"""
from __future__ import annotations

import json
import uuid
from typing import Any

from agents import RunContextWrapper, function_tool
from chatkit.agents import AgentContext

from app.chatkit.context import AgentKitContext

# Tool input strictness is enforced by ``function_tool(strict_mode=True)`` (the
# SDK default), which calls ``ensure_strict_json_schema`` and sets
# ``additionalProperties: False`` on every generated schema. Verified by
# ``tests/test_tool_schemas.py`` — the unit-level guard for AI-04 / Pitfall #5.
# (WR-03: a previous Pydantic input-model class layer was dead code; the
# ``function_tool`` decorator derives the schema from the function signature.)


# ---- function_tools ----------------------------------------------------------

def _failure(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    exc: Exception,
) -> str:
    """Convert an unexpected exception into a structured tool-error result so
    PersistRunHooks can capture it and the LLM can apologise/recover.

    BL-04: build the payload via ``json.dumps`` so a quote/newline/control char
    in ``str(exc)`` (extremely common in pydantic.ValidationError messages)
    cannot corrupt the JSON output. JSON-escaping is a structural integrity
    control, NOT a security boundary.

    WR-06: the 500-char cap is a LOG-NOISE / payload-size bound. It does NOT
    prevent prompt-injection — exception text from CRM is still
    attacker-influenceable and an injection payload easily fits in 500 chars.
    The actual mitigation for injection is downstream: PersistRunHooks
    normalises tool errors into a captured-error row that the agent's
    instructions never re-include in subsequent prompts, and CRM error text
    is never echoed back to the user surface verbatim. The cap is here to
    keep tool-result payloads bounded so a runaway 1MB pydantic.ValidationError
    (e.g. on a deeply-nested ResponseValidationError) does not blow log + DB
    storage budgets.
    """
    return json.dumps({
        "error": "tool_error",
        "message": f"{type(exc).__name__}: {exc!s}"[:500],
    })


@function_tool(failure_error_function=_failure)
async def get_order_status(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    order_id: uuid.UUID,
) -> dict[str, Any]:
    """Look up an order by ID. Returns order details (status, items, totals,
    customer snapshot) or an error dict on 4xx/5xx.

    Phase 7.3: identity is bound implicitly via ctx; the CrmClient asserts
    the order belongs to the bound customer and returns the canonical 404-shape
    if not (no existence leak).
    """
    return await ctx.context.request_context.crm.get_order(
        order_id,
        expected_customer_id=ctx.context.request_context.customer_id,
    )


@function_tool(failure_error_function=_failure)
async def list_my_orders(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
) -> dict[str, Any]:
    """List orders for the current user. Identity is bound implicitly via
    ``ctx`` — Phase 7.3 LOCKED no-arg semantics."""
    return await ctx.context.request_context.crm.list_my_orders(
        customer_id=ctx.context.request_context.customer_id,
    )


@function_tool(failure_error_function=_failure)
async def get_order_tracking(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    order_id: uuid.UUID,
) -> dict[str, Any]:
    """Look up shipment tracking metadata for an order. Phase 7.3 ownership
    check applies — orders not belonging to the bound customer return the
    canonical 404-shape."""
    return await ctx.context.request_context.crm.get_order_tracking(
        order_id,
        expected_customer_id=ctx.context.request_context.customer_id,
    )
