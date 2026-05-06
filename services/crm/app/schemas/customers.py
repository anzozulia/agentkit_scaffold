"""Pydantic v2 schemas for /api/customers (D-02 read + D-01..D-07 + D-19 lookup-or-create)."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints


class CustomerRead(BaseModel):
    # Phase 7.3 D-03 (LOCKED): synthetic emails use the `.local` reserved-name TLD
    # (e.g. ``alice@demo.local``). pydantic's ``EmailStr`` rejects ``.local`` per
    # email-validator's special-use-name policy, which would block the
    # lookup-or-create endpoint from ever returning a ``CustomerRead``. Relax to
    # plain ``str`` here — the DB column ``customers.email`` is ``String(255)
    # UNIQUE NOT NULL`` so format/uniqueness invariants live at the persistence
    # layer (where they belong); Pydantic-level email validation was defence-in-
    # depth that conflicts with the LOCKED D-03 demo email format.
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    id: uuid.UUID
    name: str
    email: str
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
