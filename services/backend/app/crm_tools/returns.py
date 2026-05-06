"""Returns specialist tools (D-13; AI-03; Phase 7.3 identity binding).

Includes mutating tools — Pitfall #10 ONLY ALLOWED HERE.

``cancel_order`` and ``create_return`` are the only LLM-driven mutators in v1.
The Returns specialist also handles policy questions via ``instructions``
(D-02 30-day policy seeded in ``agent_configs.instructions``); NO ``/api/faqs``
tool exists per Phase 2 scope (CRM-06 was removed; CONTEXT.md
``<canonical_refs>``).

Phase 7.3: tool signatures UNCHANGED; bodies pass
``expected_customer_id=ctx.context.request_context.customer_id`` so the
CrmClient methods can return the 404-shape on cross-customer access.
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
# ``tests/test_tool_schemas.py``. (WR-03: a previous Pydantic input-model
# class layer was dead code; the ``function_tool`` decorator derives the
# schema from the function signature, not from auxiliary classes.)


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
async def cancel_order(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    order_id: uuid.UUID,
) -> dict[str, Any]:
    """Cancel an order. Returns the updated order on success; returns
    ``{"error":409, ...}`` if the order is already cancelled or shipped
    (Phase 2 D-08).

    Phase 7.3 ownership-check applies — orders not belonging to the bound
    customer return the canonical 404-shape (no existence leak)."""
    return await ctx.context.request_context.crm.cancel_order(
        order_id,
        expected_customer_id=ctx.context.request_context.customer_id,
    )


@function_tool(failure_error_function=_failure)
async def create_return(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    order_id: uuid.UUID,
    reason: str,
) -> dict[str, Any]:
    """Open a return request for an order. Status starts as 'opened' (Phase 2 D-09).

    Phase 7.3 ownership-check applies — returns cannot be opened for orders
    not belonging to the bound customer."""
    return await ctx.context.request_context.crm.create_return(
        order_id, reason,
        expected_customer_id=ctx.context.request_context.customer_id,
    )


@function_tool(failure_error_function=_failure)
async def get_return_status(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    return_id: uuid.UUID,
) -> dict[str, Any]:
    """Look up the current status of a return request.

    Phase 7.3 ownership-check applies via the new ReturnResponse.customer_id
    field (D-20)."""
    return await ctx.context.request_context.crm.get_return_status(
        return_id,
        expected_customer_id=ctx.context.request_context.customer_id,
    )
