"""Pydantic v2 schemas for /api/returns write payloads + read responses (D-09).

Phase 7.3 D-20: ``ReturnRead.customer_id`` is a denormalized snapshot from the
parent order. The Return SQLAlchemy ORM model has NO customer_id column, so
``from_attributes=True`` is deliberately dropped — routers MUST construct
ReturnRead via explicit kwargs (see services/crm/app/routers/returns.py).
"""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.return_ import ReturnStatus


class ReturnCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order_id: uuid.UUID
    reason: str = Field(min_length=1, max_length=500)


class ReturnRead(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: uuid.UUID
    order_id: uuid.UUID
    customer_id: uuid.UUID    # Phase 7.3 D-20 — denormalized snapshot from parent order
    reason: str
    status: ReturnStatus
    opened_at: datetime
