"""FastAPI auth dependency — get_current_admin (D-10).

D-10: applied as a router-level dep on /api/admin (everything except /auth/login).
Phase 6 mounts /conversations, /agents, /stats sub-routers under the same prefix
and inherits the 401 guard for free.

The bearer security helper is instantiated with auto-error suppressed so we can
control the 401 response shape — FastAPI's default would emit 403 on missing or
wrong scheme, which CONTEXT.md D-10 explicitly contradicts ('every /api/admin/*
returns 401').
"""
from __future__ import annotations

import uuid
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select

from app.auth.jwt import decode_token
from app.db import SessionDep
from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.admin_user import AdminUser

# Suppress FastAPI's auto 403 — we control the 401 response shape (D-10).
_bearer = HTTPBearer(auto_error=False)


async def get_current_admin(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    session: SessionDep,
) -> AdminUser:
    """Resolve the authenticated AdminUser or raise 401."""
    if creds is None or creds.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    try:
        payload = decode_token(creds.credentials)
        admin_uuid = uuid.UUID(payload.sub)
    except (jwt.InvalidTokenError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED) from None
    # BL-03: filter on org_id even though admin_uuid collisions across orgs
    # are statistically zero in v1 — ADR 0001 mandates org_id on every
    # SELECT so a future multi-tenant fork doesn't have to retrofit this
    # filter on the fastest-changing security path. AdminUser has the
    # org_id column shipped by Phase 3 D-08.
    admin = (
        await session.execute(
            select(AdminUser).where(
                AdminUser.id == admin_uuid,
                AdminUser.org_id == SINGLE_TENANT_ORG_ID,
            ),
        )
    ).scalar_one_or_none()
    if admin is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    return admin


# Type alias for routers (mirrors SessionDep alias style from app/db.py)
AdminDep = Annotated[AdminUser, Depends(get_current_admin)]
