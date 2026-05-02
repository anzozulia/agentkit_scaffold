"""Stub router for /api/orders. Plan 07 implements list/detail/create/cancel (D-01, D-08)."""
from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix="/orders", tags=["orders"])
