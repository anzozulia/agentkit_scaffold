"""Stub router for /api/customers. Plan 07 implements detail endpoint (D-02)."""
from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix="/customers", tags=["customers"])
