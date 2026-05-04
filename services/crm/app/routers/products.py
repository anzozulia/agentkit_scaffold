"""/api/products router — CRM-03 catalog endpoints.

Per D-03: filter set is q (free-text ILIKE on name+composition+kbju), in_stock,
min_price_cents, max_price_cents, limit, offset. Returns Page[ProductRead].
Detail endpoint returns 404 when slug not found.

Phase 5 BL-02: GET /api/products/{slug}/availability returns a slim
{slug, in_stock} payload so the Catalog specialist's check_availability tool
resolves to a stable response (the same Product row, smaller surface).

Pitfall S6 (money): all prices are int cents, never float.
"""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, or_, select

from app.db import SessionDep
from app.models.product import Product
from app.schemas.pagination import Page
from app.schemas.products import ProductRead

router = APIRouter(prefix="/products", tags=["products"])


class ProductAvailability(BaseModel):
    """Phase 5 BL-02 — slim availability shape (slug + in_stock only)."""
    model_config = ConfigDict(extra="forbid")
    slug: str
    in_stock: bool


@router.get("", response_model=Page[ProductRead])
async def list_products(
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=200)] = None,
    in_stock: Annotated[bool | None, Query()] = None,
    min_price_cents: Annotated[int | None, Query(ge=0)] = None,
    max_price_cents: Annotated[int | None, Query(ge=0)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[ProductRead]:
    """List products with D-03 filters and offset/limit pagination."""
    stmt = select(Product)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(
            Product.name.ilike(like),
            Product.composition.ilike(like),
            Product.kbju.ilike(like),
        ))
    if in_stock is not None:
        stmt = stmt.where(Product.in_stock == in_stock)
    if min_price_cents is not None:
        stmt = stmt.where(Product.price_cents >= min_price_cents)
    if max_price_cents is not None:
        stmt = stmt.where(Product.price_cents <= max_price_cents)

    total_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await session.execute(total_stmt)).scalar_one()
    items_stmt = stmt.order_by(Product.name).offset(offset).limit(limit)
    items = (await session.execute(items_stmt)).scalars().all()
    return Page[ProductRead](
        items=[ProductRead.model_validate(p) for p in items],
        total=total,
        limit=limit,
        offset=offset,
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
        select(Product.slug, Product.in_stock).where(Product.slug == slug),
    )).one_or_none()
    if product is None:
        raise HTTPException(status_code=404, detail=f"Product '{slug}' not found")
    return ProductAvailability(slug=product.slug, in_stock=product.in_stock)
