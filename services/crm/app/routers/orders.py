"""/api/orders router — CRM-04 order endpoints.

POST /api/orders — place order (resolves customer + products, snapshots prices,
denormalises customer fields per D-02).
GET /api/orders/{id} — get one order with items (selectinload to avoid N+1).
GET /api/orders — list with filters (customer_id, customer_name ILIKE per D-02).
POST /api/orders/{id}/cancel — D-08 409 guard if status in {CANCELLED, SHIPPED}.
GET /api/orders/{id}/tracking — Phase 5 BL-02: synthesised tracking metadata
    derived from order status (no separate Tracking model in v1; this endpoint
    exists so the Order Lookup specialist's get_order_tracking tool resolves).

Pitfall S6 (money): all prices are int cents, never float.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.db import SessionDep
from app.models.customer import Customer
from app.models.order import Order, OrderItem, OrderStatus
from app.models.product import Product
from app.schemas.orders import OrderCreate, OrderRead
from app.schemas.pagination import Page

router = APIRouter(prefix="/orders", tags=["orders"])


class TrackingRead(BaseModel):
    """Phase 5 BL-02 — synthesised tracking response.

    There is no Tracking model in v1; this shape is computed from the Order's
    status + placed_at so the Order Lookup specialist's get_order_tracking tool
    has a deterministic response to render. The carrier and tracking_number are
    deterministic (seeded by order id) so the demo is reproducible.
    """
    model_config = ConfigDict(extra="forbid")
    order_id: uuid.UUID
    carrier: str
    tracking_number: str
    status: str
    last_update: datetime


@router.post("", response_model=OrderRead, status_code=201)
async def place_order(payload: OrderCreate, session: SessionDep) -> OrderRead:
    """Place a new order.

    Resolves the customer (by id or email), resolves all products by slug in a single
    query, snapshots `price_cents` (or `discount_cents` when present) onto each
    `OrderItem.price_cents_snapshot`, computes `total_cents`, and denormalises the
    customer name + email onto the Order per D-02 so admin display survives renames.
    """
    # Resolve customer (D-02 source for the denorm snapshot)
    if payload.customer_id is None and payload.customer_email is None:
        raise HTTPException(400, "Either customer_id or customer_email is required")
    # WR-05: reject ambiguous payloads where both id and email are present. Without
    # this guard, an inconsistent pair (id of customer A + email of customer B)
    # silently resolves to customer A — a contract trap for clients.
    if payload.customer_id is not None and payload.customer_email is not None:
        raise HTTPException(
            400, "Provide exactly one of customer_id or customer_email, not both",
        )
    if payload.customer_id is not None:
        customer = (await session.execute(
            select(Customer).where(Customer.id == payload.customer_id),
        )).scalar_one_or_none()
        if customer is None:
            raise HTTPException(404, f"Customer {payload.customer_id} not found")
    else:
        # WR-02: emails are case-insensitive per RFC 5321 §2.4. Pydantic EmailStr does
        # not lowercase, so a customer registered as "Anna@Example.com" must still be
        # findable via "anna@example.com". Normalise both sides via func.lower().
        customer = (await session.execute(
            select(Customer).where(
                func.lower(Customer.email) == payload.customer_email.lower(),
            ),
        )).scalar_one_or_none()
        if customer is None:
            raise HTTPException(404, f"Customer {payload.customer_email} not found")

    # Resolve products + compute totals
    slugs = [it.product_slug for it in payload.items]
    products_map: dict[str, Product] = {p.slug: p for p in (await session.execute(
        select(Product).where(Product.slug.in_(slugs)),
    )).scalars().all()}
    missing = set(slugs) - set(products_map.keys())
    if missing:
        raise HTTPException(404, f"Unknown products: {sorted(missing)}")
    # WR-06: refuse to place an order against out-of-stock products. Without this
    # guard the snapshot prices and total_cents would be reported as if the items
    # were available, and downstream cancellation / returns flows can't tell
    # "ordered out-of-stock" from "ordered in-stock and later went out".
    out_of_stock = sorted(p.slug for p in products_map.values() if not p.in_stock)
    if out_of_stock:
        raise HTTPException(409, f"Out of stock: {out_of_stock}")

    items: list[OrderItem] = []
    total = 0
    for it in payload.items:
        prod = products_map[it.product_slug]
        snap = prod.discount_cents if prod.discount_cents is not None else prod.price_cents
        items.append(OrderItem(
            product_id=prod.id,
            product_slug=prod.slug,
            product_name=prod.name,       # quick-260517-tmj snapshot (mirrors D-02 customer_name)
            quantity=it.quantity,
            price_cents_snapshot=snap,
        ))
        total += snap * it.quantity

    order = Order(
        customer_id=customer.id,
        customer_name=customer.name,    # D-02 denorm snapshot
        customer_email=customer.email,  # D-02 denorm snapshot
        status=OrderStatus.PENDING,
        total_cents=total,
        placed_at=datetime.now(UTC),
        items=items,
    )
    session.add(order)
    await session.flush()
    await session.refresh(order, attribute_names=["items"])
    return OrderRead.model_validate(order)


@router.get("/{order_id}", response_model=OrderRead)
async def get_order(order_id: uuid.UUID, session: SessionDep) -> OrderRead:
    """Get a single order with its items (selectinload to avoid N+1)."""
    order = (await session.execute(
        select(Order).where(Order.id == order_id).options(selectinload(Order.items)),
    )).scalar_one_or_none()
    if order is None:
        raise HTTPException(404, f"Order {order_id} not found")
    return OrderRead.model_validate(order)


@router.get("", response_model=Page[OrderRead])
async def list_orders(
    session: SessionDep,
    customer_id: Annotated[uuid.UUID | None, Query()] = None,
    customer_name: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[OrderRead]:
    """List orders. ?customer_id= exact-match; ?customer_name= ILIKE on denormalised name (D-02)."""
    stmt = select(Order).options(selectinload(Order.items))
    if customer_id is not None:
        stmt = stmt.where(Order.customer_id == customer_id)
    if customer_name is not None:
        stmt = stmt.where(Order.customer_name.ilike(f"%{customer_name}%"))

    total_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await session.execute(total_stmt)).scalar_one()
    items_stmt = stmt.order_by(Order.placed_at.desc()).offset(offset).limit(limit)
    items = (await session.execute(items_stmt)).scalars().all()
    return Page[OrderRead](
        items=[OrderRead.model_validate(o) for o in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{order_id}/tracking", response_model=TrackingRead)
async def get_order_tracking(
    order_id: uuid.UUID, session: SessionDep,
) -> TrackingRead:
    """Phase 5 BL-02: synthesised tracking metadata for an order.

    There is no real shipment carrier integration in v1; the response is
    computed deterministically from the order's status + placed_at so the
    Order Lookup specialist's get_order_tracking tool resolves to a plausible
    payload for the demo. The mapping:
      - PENDING / CONFIRMED  -> "label_created"
      - SHIPPED              -> "in_transit" (last_update = placed_at + 1 day)
      - DELIVERED            -> "delivered"  (last_update = placed_at + 3 days)
      - CANCELLED            -> 409 (no tracking for a cancelled order)
    """
    order = (await session.execute(
        select(Order).where(Order.id == order_id),
    )).scalar_one_or_none()
    if order is None:
        raise HTTPException(404, f"Order {order_id} not found")
    if order.status == OrderStatus.CANCELLED:
        raise HTTPException(409, "Cancelled orders have no tracking")
    status_map = {
        OrderStatus.PENDING: ("label_created", timedelta(0)),
        OrderStatus.CONFIRMED: ("label_created", timedelta(0)),
        OrderStatus.SHIPPED: ("in_transit", timedelta(days=1)),
        OrderStatus.DELIVERED: ("delivered", timedelta(days=3)),
    }
    tracking_status, since_placed = status_map[order.status]
    # Deterministic synthetic tracking number: derive from order id hex.
    tracking_number = f"TR-{order.id.hex[:12].upper()}"
    return TrackingRead(
        order_id=order.id,
        carrier="DemoExpress",
        tracking_number=tracking_number,
        status=tracking_status,
        last_update=order.placed_at + since_placed,
    )


@router.post("/{order_id}/cancel", response_model=OrderRead)
async def cancel_order(order_id: uuid.UUID, session: SessionDep) -> OrderRead:
    """Cancel an order. D-08: 409 if status in {CANCELLED, SHIPPED}."""
    order = (await session.execute(
        select(Order).where(Order.id == order_id).options(selectinload(Order.items)),
    )).scalar_one_or_none()
    if order is None:
        raise HTTPException(404, f"Order {order_id} not found")
    if order.status in {OrderStatus.CANCELLED, OrderStatus.SHIPPED}:
        raise HTTPException(409, f"Cannot cancel order in status '{order.status.value}'")
    order.status = OrderStatus.CANCELLED
    await session.flush()
    await session.refresh(order, attribute_names=["items"])
    return OrderRead.model_validate(order)
