"""Admin auth endpoints — D-10.

Two routers exposed:
- public_router: /login only (no auth)
- protected_router: /logout + /me (requires bearer; admin/__init__.py applies the dep)

This split lets admin/__init__.py mount /login WITHOUT get_current_admin and
everything else WITH get_current_admin via APIRouter(dependencies=[...]).
"""
from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from app.api.admin.schemas import AdminMeResponse, LoginRequest, LoginResponse
from app.auth.dependencies import AdminDep
from app.auth.jwt import encode_token
from app.auth.passwords import verify_password
from app.db import SessionDep
from app.persistence.models.admin_user import AdminUser

# /login is intentionally on its own router so admin/__init__.py can mount it
# WITHOUT the get_current_admin guard.
public_router = APIRouter(tags=["admin-auth"])

# /logout + /me get the get_current_admin dep applied by admin/__init__.py.
protected_router = APIRouter(tags=["admin-auth"])


@public_router.post("/login", response_model=LoginResponse)
async def login(body: LoginRequest, session: SessionDep) -> LoginResponse:
    """Authenticate admin via email + password; return JWT.

    D-10: returns 401 on bad creds without leaking which check failed.
    Updates admin.last_login_at on success (D-09).
    """
    # Normalize email to lowercase for case-insensitive lookup (T-03-06-04 mitigation).
    email_normalized = body.email.lower()
    admin = (
        await session.execute(
            select(AdminUser).where(AdminUser.email == email_normalized),
        )
    ).scalar_one_or_none()
    if admin is None or not verify_password(body.password, admin.password_hash):
        # SAME response on no-such-admin and wrong-password — no enumeration vector.
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    admin.last_login_at = datetime.now(UTC)
    token, exp = encode_token(admin.id, admin.email)
    return LoginResponse(access_token=token, expires_at=exp)


@protected_router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(_admin: AdminDep) -> Response:
    """D-09: stateless logout. Client discards token; no DB write, no Redis denylist."""
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@protected_router.get("/me", response_model=AdminMeResponse)
async def me(admin: AdminDep) -> AdminMeResponse:
    """Return the authenticated admin (id, email, created_at, last_login_at).

    The response model excludes the admin's hashed credential field so it can
    never leak (T-03-06-02).
    """
    return AdminMeResponse.model_validate(admin)
