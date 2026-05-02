"""Pydantic v2 schemas for /api/returns write payloads + read responses (D-09)."""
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
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    id: uuid.UUID
    order_id: uuid.UUID
    reason: str
    status: ReturnStatus
    opened_at: datetime
