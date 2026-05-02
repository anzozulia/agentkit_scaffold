"""Stub router for /api/products. Plan 07 implements list + detail endpoints (D-03)."""
from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix="/products", tags=["products"])
