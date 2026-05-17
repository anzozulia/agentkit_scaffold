"""Customer-info tools (Phase quick-260517-k7a; AI-03; Phase 7.3 identity binding).

Single tool: ``get_my_customer_info`` — zero-arg, identity-bound via
``ctx.context.request_context.customer_id``. Mirrors the
``list_my_orders`` no-arg semantics established in Phase 7.3 D-12 / D-14
(the LLM cannot pass ``customer_id`` / ``customer_name`` / ``user_id`` /
``user_name`` through any tool schema; ``test_tool_schemas.py`` enforces).

``failure_error_function`` ensures exceptions raised by the wrapper itself
surface to PersistRunHooks via ``on_tool_end``'s ``result`` parameter
(RESEARCH §"Hook fired on tool error / cancellation"). Reuses the
``_failure`` helper from ``crm_tools.order`` so the JSON-escaping
guarantee (BL-04) and the 500-char cap (WR-06) stay consistent across
modules.

Quick-260517-k7a: this tool exposes the read-side ``GET /customers/{id}``
endpoint to the agent so the user can ask "what's my email?" / "коли я
зареєструвався?". The write-side ``lookup_customer(name)`` stays at the
``/session`` boundary (NOT exposed as a tool — Phase 7.3 D-19 LOCKED).
"""
from __future__ import annotations

from typing import Any

from agents import RunContextWrapper, function_tool
from chatkit.agents import AgentContext

from app.chatkit.context import AgentKitContext
from app.crm_tools.order import _failure


@function_tool(failure_error_function=_failure)
async def get_my_customer_info(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
) -> dict[str, Any]:
    """Return basic info about the current user (name, email, created_at).

    Quick-260517-k7a: identity-bound — ``customer_id`` is read from
    ``ctx.context.request_context.customer_id`` (Phase 7.3 D-12 invariant).
    Returns the customer's profile dict on success, or ``{"error":
    "customer_not_found", "message": ...}`` if the CRM no longer has a row
    for the bound id (extremely unlikely on the demo path; surfaced for
    completeness).
    """
    return await ctx.context.request_context.crm.get_customer(
        ctx.context.request_context.customer_id,
    )
