"""Backend admin API — /api/admin/* router assembly (D-10).

Phase 3: /auth/login (public) + /auth/logout + /auth/me (protected).
Phase 6: /conversations + /agents + /stats sub-routers + /ws sibling router.

Mount strategy:
- public_router holds /auth/login (no auth required)
- authenticated_router holds everything else, with get_current_admin applied
  as a router-level dep — every endpoint mounted on this router auto-401s
  without a bearer.
- ws_router (Phase 6 / D-48) is mounted as a SIBLING to authenticated_router
  because subprotocol auth doesn't compose with HTTP bearer dep — auth is
  parsed inside the WS handler (app/auth/ws.py).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.admin.agents import router as agents_router
from app.api.admin.auth import protected_router as auth_protected_router
from app.api.admin.auth import public_router as auth_public_router
from app.api.admin.conversations import router as conversations_router
from app.api.admin.stats import router as stats_router
from app.api.admin.ws import ws_router
from app.auth.dependencies import get_current_admin

# /api/admin parent.
admin_router = APIRouter(prefix="/admin")

# Public surface: /api/admin/auth/login only (the gate to get a token).
admin_router.include_router(auth_public_router, prefix="/auth")

# Protected surface: /api/admin/auth/{logout,me} + Phase 6 sub-routers.
authenticated_router = APIRouter(dependencies=[Depends(get_current_admin)])
authenticated_router.include_router(auth_protected_router, prefix="/auth")
authenticated_router.include_router(conversations_router, prefix="/conversations")
authenticated_router.include_router(agents_router, prefix="/agents")
authenticated_router.include_router(stats_router, prefix="/stats")
admin_router.include_router(authenticated_router)

# Phase 6 / D-48: WS sibling — auth lives in handler (subprotocol JWT) and
# does NOT compose with the HTTP bearer dep on authenticated_router. Mounted
# directly on admin_router so its full path is /api/admin/ws/conversations/{id}.
admin_router.include_router(ws_router)

__all__ = ["admin_router"]
