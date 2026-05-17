"""Hand-written Pydantic v2 mirrors of CRM REST responses (D-15).

The CRM-side source of truth lives in services/crm/app/schemas/. NO codegen
(REQUIREMENTS Out of scope locks this). Drift between the two is caught by
test_crm_client.py round-tripping a real CRM-shaped fixture.

Convention:
- Drop ``from_attributes=True`` — backend validates from JSON, not ORM rows.
- ``model_config = ConfigDict(extra="forbid")`` — forward-compat strictness.
- Enum string values match CRM enums verbatim (cross-service contract).

Phase 7.3:
- ``ReturnResponse`` gains ``customer_id: uuid.UUID`` mirroring CRM's
  ``ReturnRead.customer_id`` (D-20 response-layer denorm from parent order).
- ``ProductsTruncatedPage`` mirrors CRM's new envelope (D-10).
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
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class OrderItemResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_slug: str
    product_name: str         # quick-260517-tmj — mirrors CRM OrderItemRead.product_name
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
    """Legacy Phase 5 envelope. Phase 7.3 uses ``ProductsTruncatedPage``;
    this class is retained for any external callers / future reuse but the
    LLM-facing search_products path no longer depends on it."""
    model_config = ConfigDict(extra="forbid")
    items: list[ProductResponse]
    total: int
    limit: int
    offset: int


class ProductsTruncatedPage(BaseModel):
    """Phase 7.3 D-10 — backend mirror of CRM ``ProductsTruncatedPage``.

    Always returned by ``GET /api/products`` after Phase 7.3. Fields:
    - ``items`` — first ``limit`` rows (alphabetical by name).
    - ``total`` — total matching rows in the catalog (post-filter).
    - ``truncated`` — True iff ``total > 1000`` (D-09 cap).
    - ``hint`` — guidance string for the agent when truncated; ``""`` otherwise.
    """
    model_config = ConfigDict(extra="forbid")
    items: list[ProductResponse]
    total: int
    truncated: bool
    hint: str


class ProductAvailabilityResponse(BaseModel):
    """Phase 5 BL-02 — mirror of CRM's GET /api/products/{slug}/availability.

    quick-260517-tmj: added ``name`` so the agent gets a display label without
    a second get_product() round-trip — the mono-agent prompt's "ВІДОБРАЖЕННЯ
    ДАНИХ КОРИСТУВАЧУ" rules require Ukrainian names, never slugs, in user-facing
    responses.
    """
    model_config = ConfigDict(extra="forbid")
    slug: str
    name: str                 # quick-260517-tmj — mirrors CRM ProductAvailability.name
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
    customer_id: uuid.UUID    # Phase 7.3 D-20 — mirrors CRM-side ReturnRead.customer_id
    reason: str
    status: ReturnStatus
    opened_at: datetime
    resolved_at: datetime | None = None


# ---- Customers (Phase quick-260517-k7a) ----------------------------------

class CustomerResponse(BaseModel):
    """Phase quick-260517-k7a — mirror of CRM-side CustomerRead.

    Matches services/crm/app/schemas/customers.py:CustomerRead (id / name /
    email / created_at). Email is plain ``str`` (not ``EmailStr``) because
    Phase 7.3 D-03 LOCKED synthetic emails on ``.local`` TLD which
    ``email-validator`` rejects — same rationale as the CRM side.
    """
    model_config = ConfigDict(extra="forbid")
    id: uuid.UUID
    name: str
    email: str
    created_at: datetime
