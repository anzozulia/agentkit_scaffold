"""Pydantic v2 schemas for /api/products read responses.

No ProductCreate — products only enter the DB via the seeder (D-04, D-07).
"""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ProductRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    id: uuid.UUID
    slug: str
    name: str
    kbju: str | None
    volume: str | None
    composition: str | None
    price_cents: int
    discount_cents: int | None
    in_stock: bool
    image_filename: str | None
    created_at: datetime
