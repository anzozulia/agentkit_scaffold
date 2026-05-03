"""Pydantic v2 schemas for /api/admin/auth/* — D-10."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr


class LoginRequest(BaseModel):
    """POST /api/admin/auth/login body."""
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str


class LoginResponse(BaseModel):
    """POST /api/admin/auth/login 200 response."""
    model_config = ConfigDict(extra="forbid")

    access_token: str
    expires_at: int  # unix seconds (UTC)


class AdminMeResponse(BaseModel):
    """GET /api/admin/auth/me 200 response.

    The schema deliberately omits the admin's hashed credential field so it can
    never leak via the ``/me`` endpoint. ``from_attributes`` ORM mode lets
    Pydantic construct directly from the ``AdminUser`` row (D-10, T-03-06-02).
    """
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: uuid.UUID
    email: EmailStr
    created_at: datetime
    last_login_at: datetime | None
