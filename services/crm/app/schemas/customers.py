"""Pydantic v2 schema for /api/customers read response (D-02)."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr


class CustomerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    id: uuid.UUID
    name: str
    email: EmailStr
    created_at: datetime
