"""Backend admin API — /api/admin/* router assembly (D-10).

Phase 3: /auth/login (public) + /auth/logout + /auth/me (protected).
Phase 6: /conversations + /agents + /stats sub-routers will mount here and
inherit the get_current_admin guard.

Mount strategy:
- public_router holds /auth/login (no auth required)
- authenticated_router holds everything else, with get_current_admin applied
  as a router-level dep — every endpoint mounted on this router auto-401s
  without a bearer.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.admin.auth import protected_router as auth_protected_router
from app.api.admin.auth import public_router as auth_public_router
from app.auth.dependencies import get_current_admin

# /api/admin parent. Public endpoints mount directly; protected endpoints mount
# under the authenticated_router so the bearer guard fires automatically.
admin_router = APIRouter(prefix="/admin")

# Public surface: /api/admin/auth/login only (the gate to get a token).
admin_router.include_router(auth_public_router, prefix="/auth")

# Protected surface: /api/admin/auth/{logout,me} + Phase 6 sub-routers (later).
authenticated_router = APIRouter(dependencies=[Depends(get_current_admin)])
authenticated_router.include_router(auth_protected_router, prefix="/auth")
admin_router.include_router(authenticated_router)

__all__ = ["admin_router"]
