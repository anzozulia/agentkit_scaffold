"""Returns specialist tools (D-13; AI-03). Includes mutating tools — Pitfall #10
ONLY ALLOWED HERE.

``cancel_order`` and ``create_return`` are the only LLM-driven mutators in v1.
The Returns specialist also handles policy questions via ``instructions``
(D-02 30-day policy seeded in ``agent_configs.instructions``); NO ``/api/faqs``
tool exists per Phase 2 scope (CRM-06 was removed; CONTEXT.md
``<canonical_refs>``).
"""
from __future__ import annotations

import uuid
from typing import Any

from agents import RunContextWrapper, function_tool
from chatkit.agents import AgentContext
from pydantic import BaseModel, ConfigDict

from app.chatkit.context import AgentKitContext


class CancelOrderInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order_id: uuid.UUID


class CreateReturnInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order_id: uuid.UUID
    reason: str


class GetReturnStatusInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    return_id: uuid.UUID


def _failure(ctx: Any, exc: BaseException) -> str:
    return f'{{"error":"tool_error","message":"{type(exc).__name__}: {exc!s}"}}'


@function_tool(failure_error_function=_failure)
async def cancel_order(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    order_id: uuid.UUID,
) -> dict[str, Any]:
    """Cancel an order. Returns the updated order on success; returns
    ``{"error":409, ...}`` if the order is already cancelled or shipped
    (Phase 2 D-08)."""
    return await ctx.context.request_context.crm.cancel_order(order_id)


@function_tool(failure_error_function=_failure)
async def create_return(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    order_id: uuid.UUID,
    reason: str,
) -> dict[str, Any]:
    """Open a return request for an order. Status starts as 'opened' (Phase 2 D-09)."""
    return await ctx.context.request_context.crm.create_return(order_id, reason)


@function_tool(failure_error_function=_failure)
async def get_return_status(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    return_id: uuid.UUID,
) -> dict[str, Any]:
    """Look up the current status of a return request."""
    return await ctx.context.request_context.crm.get_return_status(return_id)
