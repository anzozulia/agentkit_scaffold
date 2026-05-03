"""Integration tests for GET /api/admin/auth/me — Plan 06 contract.

Covers:
- 401 without bearer (router-level Depends(get_current_admin) fires)
- 401 with malformed bearer (e.g. "Bearer not-a-jwt")
- 401 with expired bearer (token exp in past)
- 401 with valid-shape but unknown-admin token (DB lookup returns None)
- 200 with valid bearer returns AdminMeResponse — id, email, created_at, last_login_at
- AdminMeResponse NEVER includes password_hash (T-03-06-02)
"""
from __future__ import annotations

import time
import uuid

import jwt as pyjwt
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import encode_token
from app.auth.passwords import hash_password
from app.persistence.models.admin_user import AdminUser
from app.settings import settings


async def _seed_admin(session: AsyncSession, email: str = "me-admin@example.com") -> AdminUser:
    """Insert an admin row. id + created_at use client-side defaults so we
    skip session.refresh() (which interacts badly with asyncpg pool teardown
    when the same engine is also driven by the FastAPI dep stack in client.*).
    """
    admin = AdminUser(email=email, password_hash=hash_password("any-password"))
    session.add(admin)
    await session.commit()
    return admin


@pytest.mark.asyncio
async def test_me_returns_401_without_bearer(client: AsyncClient) -> None:
    """No Authorization header → 401 (router-level dep fires; ROADMAP SC4)."""
    resp = await client.get("/api/admin/auth/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me_returns_401_with_malformed_bearer(client: AsyncClient) -> None:
    """Malformed JWT → 401 (decode_token raises; dep catches; from None defense)."""
    resp = await client.get(
        "/api/admin/auth/me",
        headers={"Authorization": "Bearer not.a.valid.jwt"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me_returns_401_with_expired_token(client: AsyncClient) -> None:
    """Token with exp in past → 401 (jwt.ExpiredSignatureError caught)."""
    expired_payload = {
        "sub": str(uuid.uuid4()),
        "email": "x@y.z",
        "iat": int(time.time()) - 7200,
        "exp": int(time.time()) - 3600,  # 1h ago — past
    }
    secret = settings.jwt_secret.get_secret_value()
    expired_token = pyjwt.encode(expired_payload, secret, algorithm="HS256")
    resp = await client.get(
        "/api/admin/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me_returns_401_when_admin_row_missing(client: AsyncClient) -> None:
    """Valid-shape token but no AdminUser row → 401 (DB lookup returns None)."""
    # Token sub = a UUID not in the DB (no seed).
    nonexistent_id = uuid.uuid4()
    token, _ = encode_token(nonexistent_id, "ghost@example.com")
    resp = await client.get(
        "/api/admin/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me_returns_200_with_valid_bearer_and_no_password_hash(
    client: AsyncClient, session: AsyncSession
) -> None:
    """Valid bearer + seeded admin → 200 AdminMeResponse without password_hash leak."""
    admin = await _seed_admin(session, email="me-admin@example.com")
    token, _ = encode_token(admin.id, admin.email)
    resp = await client.get(
        "/api/admin/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    body = resp.json()
    # AdminMeResponse fields per Plan 06 schemas.py
    assert body["email"] == "me-admin@example.com"
    assert "id" in body
    assert "created_at" in body
    # last_login_at is nullable — may be None or a datetime string.
    assert "last_login_at" in body
    # T-03-06-02: password_hash MUST NEVER appear in the response body.
    assert "password_hash" not in body, (
        f"password_hash leaked in /me response: {body}"
    )


@pytest.mark.asyncio
async def test_me_authorization_scheme_is_case_insensitive(
    client: AsyncClient, session: AsyncSession
) -> None:
    """RFC 7235: HTTP scheme is case-insensitive. dep should accept 'bearer' (lowercase)."""
    admin = await _seed_admin(session, email="case-test@example.com")
    token, _ = encode_token(admin.id, admin.email)
    resp = await client.get(
        "/api/admin/auth/me",
        headers={"Authorization": f"bearer {token}"},  # lowercase 'bearer'
    )
    assert resp.status_code == 200, f"case-insensitive Authorization failed: {resp.text}"
