"""Order + OrderItem models with OrderStatus enum.

D-02: Order carries denormalised customer_name + customer_email snapshots so admin
display survives Customer renames; list_orders_for_customer (Phase 5) ILIKEs against
Order.customer_name (case-insensitive).

D-06 status distribution drives the seeder; D-08 cancel guard returns 409 when
status ∈ {CANCELLED, SHIPPED}.

Postgres ENUMs are awkward to evolve (RESEARCH §"Additive Pitfall B") — the value
sets in OrderStatus + ReturnStatus are FROZEN for v1.
"""
from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import SINGLE_TENANT_ORG_ID, Base


class OrderStatus(str, enum.Enum):  # noqa: UP042  # plan must_haves: native ENUM emission
    PENDING = "pending"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    CANCELLED = "cancelled"
    DELIVERED = "delivered"


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False, default=SINGLE_TENANT_ORG_ID, index=True,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customers.id"), nullable=False, index=True,
    )
    customer_name: Mapped[str] = mapped_column(String(255), nullable=False)   # D-02 snapshot
    customer_email: Mapped[str] = mapped_column(String(255), nullable=False)  # D-02 snapshot
    status: Mapped[OrderStatus] = mapped_column(nullable=False, default=OrderStatus.PENDING)
    total_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    placed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
    )
    items: Mapped[list[OrderItem]] = relationship(
        back_populates="order", cascade="all, delete-orphan", lazy="selectin",
    )

    __table_args__ = (
        Index("ix_orders_org_id_id", "org_id", "id"),
    )


class OrderItem(Base):
    __tablename__ = "order_items"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # ADR 0001 compliance — every CRM persistence model carries org_id (no exceptions).
    # Denormalised from Order.org_id at insert time (Plan 09 seeder + Plan 07 router).
    org_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False, default=SINGLE_TENANT_ORG_ID, index=True,
    )
    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("orders.id"), nullable=False, index=True,
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id"), nullable=False, index=True,
    )
    product_slug: Mapped[str] = mapped_column(String(255), nullable=False)  # natural-key snapshot
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    price_cents_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    # quick-260517-tmj snapshot — mirrors D-02 customer_name denorm: renaming a
    # Product post-placement must not retroactively rewrite the order's display name.
    product_name: Mapped[str] = mapped_column(String(255), nullable=False)
    order: Mapped[Order] = relationship(back_populates="items")

    __table_args__ = (
        Index("ix_order_items_org_id_id", "org_id", "id"),
    )
