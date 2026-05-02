"""Stub router for /api/returns. Plan 07 implements create + detail endpoints (D-09)."""
from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix="/returns", tags=["returns"])
