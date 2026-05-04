"""Order Lookup specialist tools (D-13; AI-03).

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
"""
from __future__ import annotations

import uuid
from typing import Any

from agents import RunContextWrapper, function_tool
from chatkit.agents import AgentContext
from pydantic import BaseModel, ConfigDict

from app.chatkit.context import AgentKitContext


# ---- Pydantic input models — concrete typed fields + extra='forbid' ----

class GetOrderStatusInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order_id: uuid.UUID


class ListOrdersInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customer_name: str


class GetOrderTrackingInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order_id: uuid.UUID


# ---- function_tools ----------------------------------------------------------

def _failure(ctx: Any, exc: BaseException) -> str:
    """Convert an unexpected exception into a structured tool-error result so
    PersistRunHooks can capture it and the LLM can apologise/recover."""
    return f'{{"error":"tool_error","message":"{type(exc).__name__}: {exc!s}"}}'


@function_tool(failure_error_function=_failure)
async def get_order_status(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    order_id: uuid.UUID,
) -> dict[str, Any]:
    """Look up an order by ID. Returns order details (status, items, totals,
    customer snapshot) or an error dict on 4xx/5xx."""
    return await ctx.context.request_context.crm.get_order(order_id)


@function_tool(failure_error_function=_failure)
async def list_orders_for_customer(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    customer_name: str,
) -> dict[str, Any]:
    """List orders for a customer by name (case-insensitive ILIKE per Phase 2 D-02)."""
    return await ctx.context.request_context.crm.list_orders_by_customer_name(
        customer_name,
    )


@function_tool(failure_error_function=_failure)
async def get_order_tracking(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    order_id: uuid.UUID,
) -> dict[str, Any]:
    """Look up shipment tracking metadata for an order."""
    return await ctx.context.request_context.crm.get_order_tracking(order_id)
