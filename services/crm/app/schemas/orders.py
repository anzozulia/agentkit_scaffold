"""Pydantic v2 schemas for /api/orders write payloads + read responses.

D-02 — denormalised customer_name + customer_email on OrderRead.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.order import OrderStatus


class OrderItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_slug: str = Field(min_length=1, max_length=255)
    quantity: int = Field(ge=1, le=100)


class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customer_id: uuid.UUID | None = None
    customer_email: EmailStr | None = None
    items: list[OrderItemCreate] = Field(min_length=1, max_length=20)


class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    product_slug: str
    product_name: str         # quick-260517-tmj snapshot (mirrors D-02 customer_name)
    quantity: int
    price_cents_snapshot: int


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    id: uuid.UUID
    customer_id: uuid.UUID
    customer_name: str
    customer_email: str
    status: OrderStatus
    total_cents: int
    placed_at: datetime
    items: list[OrderItemRead]
