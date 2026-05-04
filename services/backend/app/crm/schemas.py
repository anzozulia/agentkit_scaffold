"""Hand-written Pydantic v2 mirrors of CRM REST responses (D-15).

The CRM-side source of truth lives in services/crm/app/schemas/. NO codegen
(REQUIREMENTS Out of scope locks this). Drift between the two is caught by
test_crm_client.py round-tripping a real CRM-shaped fixture.

Convention:
- Drop ``from_attributes=True`` — backend validates from JSON, not ORM rows.
- ``model_config = ConfigDict(extra="forbid")`` — forward-compat strictness.
- Enum string values match CRM enums verbatim (cross-service contract).
"""
from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict

# Enum convention mirrors services/crm/app/models/{order,return_}.py — both use
# (str, enum.Enum) and suppress UP042 for cross-service contract symmetry.
# StrEnum would also work for pure-Pydantic response models; keep the (str, Enum)
# shape to match the CRM-side definitions verbatim and ease drift comparison.


# ---- Order ----------------------------------------------------------------

class OrderStatus(str, Enum):  # noqa: UP042  # mirror CRM-side native-ENUM convention
    PENDING = "pending"
    PAID = "paid"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class OrderItemResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_slug: str
    quantity: int
    price_cents_snapshot: int


class OrderResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: uuid.UUID
    customer_id: uuid.UUID
    customer_name: str
    customer_email: str
    status: OrderStatus
    total_cents: int
    placed_at: datetime
    items: list[OrderItemResponse]


# ---- Tracking -------------------------------------------------------------

class TrackingResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order_id: uuid.UUID
    carrier: str
    tracking_number: str
    status: str
    last_update: datetime


# ---- Product / Catalog ----------------------------------------------------

class ProductResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: uuid.UUID
    slug: str
    name: str
    kbju: str | None = None
    volume: str | None = None
    composition: str | None = None
    price_cents: int
    discount_cents: int | None = None
    in_stock: bool
    image_filename: str | None = None
    created_at: datetime


class ProductsPage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[ProductResponse]
    total: int
    limit: int
    offset: int


class ProductAvailabilityResponse(BaseModel):
    """Phase 5 BL-02 — mirror of CRM's GET /api/products/{slug}/availability."""
    model_config = ConfigDict(extra="forbid")
    slug: str
    in_stock: bool


# ---- Returns --------------------------------------------------------------

class ReturnStatus(str, Enum):  # noqa: UP042  # mirror CRM-side native-ENUM convention
    OPENED = "opened"
    APPROVED = "approved"
    REJECTED = "rejected"
    RESOLVED = "resolved"


class ReturnResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: uuid.UUID
    order_id: uuid.UUID
    reason: str
    status: ReturnStatus
    opened_at: datetime
    resolved_at: datetime | None = None
