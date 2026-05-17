"""/api/products router — CRM-03 catalog endpoints.

Phase 7.3 contract changes (D-08 / D-09 / D-10 / D-11):
- ``?q=`` is REJECTED with 400 (the agents do their own filtering).
- ``min_price`` / ``max_price`` parameters (renamed from ``*_cents`` —
  the seed is integer UAH, not cents).
- ``limit`` upper bound = 1000 (D-09 catalog cap).
- Response shape = ``ProductsTruncatedPage`` with ``{items, total, truncated, hint}``.

Phase 5 BL-02: GET /api/products/{slug}/availability returns a slim
{slug, in_stock} payload so the Catalog specialist's check_availability tool
resolves to a stable response (the same Product row, smaller surface).

Pitfall S6 (money): Product.price_cents is integer (DB column name retained
for v1; rename deferred — see CONTEXT.md <deferred>). The seed populates the
column with integer UAH amounts; the parameter rename surfaces the unit at the
boundary without touching the schema.
"""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select

from app.db import SessionDep
from app.models.product import Product
from app.schemas.products import ProductRead, ProductsTruncatedPage

router = APIRouter(prefix="/products", tags=["products"])


# D-09 cap — locked at 1000 per phase 7.3.
_CATALOG_CAP: int = 1000


class ProductAvailability(BaseModel):
    """Phase 5 BL-02 — slim availability shape (slug + name + in_stock).

    quick-260517-tmj: added ``name`` so the agent has a human-readable label
    without a second ``get_product()`` round-trip — the mono-agent prompt's
    "ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ" rules require Ukrainian names, never
    slugs, in user-facing responses.
    """
    model_config = ConfigDict(extra="forbid")
    slug: str
    name: str
    in_stock: bool


@router.get("", response_model=ProductsTruncatedPage)
async def list_products(
    request: Request,
    session: SessionDep,
    in_stock: Annotated[bool | None, Query()] = None,
    min_price: Annotated[int | None, Query(ge=0)] = None,
    max_price: Annotated[int | None, Query(ge=0)] = None,
    limit: Annotated[int, Query(ge=1, le=_CATALOG_CAP)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ProductsTruncatedPage:
    """List products. Phase 7.3:

    - D-08: ``?q=`` is REJECTED with 400 (the agents do their own free-text
      reasoning over the catalog).
    - D-11 parameter rename: min_price / max_price (the seed is integer UAH,
      not cents; the underlying ``Product.price_cents`` DB column name is
      misleading and stays out of scope to rename in v1).
    - D-09 cap: limit upper-bounded at 1000.
    - D-10 envelope: response shape always {items, total, truncated, hint}.
    """
    if "q" in request.query_params:
        raise HTTPException(
            status_code=400,
            detail=(
                "parameter q is no longer supported; "
                "pass structured filters instead (in_stock, min_price, max_price)"
            ),
        )

    stmt = select(Product)
    if in_stock is not None:
        stmt = stmt.where(Product.in_stock == in_stock)
    if min_price is not None:
        stmt = stmt.where(Product.price_cents >= min_price)
    if max_price is not None:
        stmt = stmt.where(Product.price_cents <= max_price)

    total_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await session.execute(total_stmt)).scalar_one()
    items_stmt = stmt.order_by(Product.name).offset(offset).limit(limit)
    items = (await session.execute(items_stmt)).scalars().all()

    truncated = total > _CATALOG_CAP
    hint = (
        f"Catalog has {total} products; showing first {_CATALOG_CAP}. "
        f"Pass filters to narrow."
        if truncated else ""
    )
    return ProductsTruncatedPage(
        items=[ProductRead.model_validate(p) for p in items],
        total=total,
        truncated=truncated,
        hint=hint,
    )


@router.get("/{slug}", response_model=ProductRead)
async def get_product(slug: str, session: SessionDep) -> ProductRead:
    """Get a single product by slug (natural key)."""
    product = (await session.execute(
        select(Product).where(Product.slug == slug),
    )).scalar_one_or_none()
    if product is None:
        raise HTTPException(status_code=404, detail=f"Product '{slug}' not found")
    return ProductRead.model_validate(product)


@router.get("/{slug}/availability", response_model=ProductAvailability)
async def get_product_availability(
    slug: str, session: SessionDep,
) -> ProductAvailability:
    """Phase 5 BL-02: slim availability check (slug + in_stock).

    Backed by the same Product row as get_product; exposed as a separate
    endpoint so the Catalog specialist's check_availability tool has a
    dedicated, smaller-surface response (the LLM does not need full kbju /
    composition / image_filename payload to answer 'is X in stock?').
    """
    product = (await session.execute(
        select(Product.slug, Product.name, Product.in_stock).where(Product.slug == slug),
    )).one_or_none()
    if product is None:
        raise HTTPException(status_code=404, detail=f"Product '{slug}' not found")
    return ProductAvailability(
        slug=product.slug, name=product.name, in_stock=product.in_stock,
    )
