"""Catalog specialist tools (D-13; AI-03). Read-only.

Pitfall #5 + AI-04: every input model uses concrete typed fields with
``extra='forbid'``. NO ``dict[str, Any]``, NO bare ``list``, NO
``Optional[Union[A,B,C]]``.
"""
from __future__ import annotations

from typing import Any

from agents import RunContextWrapper, function_tool
from chatkit.agents import AgentContext
from pydantic import BaseModel, ConfigDict

from app.chatkit.context import AgentKitContext


class SearchProductsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    q: str | None = None
    in_stock: bool | None = None
    min_price_cents: int | None = None
    max_price_cents: int | None = None
    limit: int = 20
    offset: int = 0


class GetProductInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slug: str


class CheckAvailabilityInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slug: str


def _failure(ctx: Any, exc: BaseException) -> str:
    return f'{{"error":"tool_error","message":"{type(exc).__name__}: {exc!s}"}}'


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
