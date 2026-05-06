"""Pydantic v2 schemas for /api/customers (D-02 read + D-01..D-07 + D-19 lookup-or-create)."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, StringConstraints


class CustomerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    id: uuid.UUID
    name: str
    email: EmailStr
    created_at: datetime


class CustomerLookupRequest(BaseModel):
    """POST /api/customers/lookup body — D-01.

    StringConstraints enforces:
    - min_length=1 (after strip): empty / whitespace-only -> 422
    - max_length=255 (after strip): oversize -> 422
    - strip_whitespace=True: leading/trailing whitespace stripped before length check
    """

    model_config = ConfigDict(extra="forbid")

    name: Annotated[
        str,
        StringConstraints(min_length=1, max_length=255, strip_whitespace=True),
    ]


class CustomerLookupResponse(BaseModel):
    """POST /api/customers/lookup 200 response — D-02.

    `created` distinguishes brand-new vs returning users so backend can
    persist `Conversation.is_new_customer` and admin can render the
    'New customer' badge (Phase 7.3 D-16 / D-18).
    """

    model_config = ConfigDict(extra="forbid")

    customer: CustomerRead
    created: bool
