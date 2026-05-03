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
async def test_me_returns_401_with_non_uuid_sub_in_token(client: AsyncClient) -> None:
    """A JWT signed with the live secret but with a non-UUID sub claim must
    return 401, NOT 500.

    Regression test for CR-02 (gap closure plan 03-11). Before the fix,
    `uuid.UUID(payload.sub)` in get_current_admin was outside the
    `except jwt.InvalidTokenError` envelope; ValueError on a non-UUID
    sub bypassed the catch and produced HTTP 500. After the fix, the
    uuid parse is hoisted into the try block and the except clause
    catches both jwt.InvalidTokenError and ValueError.

    The forged token has all 4 required claims (sub, email, iat, exp) so
    decode_token's CR-01 fix does NOT short-circuit this test — the failure
    mode under exercise is specifically the post-decode UUID parse.
    """
    forged_payload = {
        "sub": "not-a-uuid",  # the bug surface — uuid.UUID() raises ValueError on this
        "email": "x@y.z",
        "iat": int(time.time()),
        "exp": int(time.time()) + 3600,
    }
    secret = settings.jwt_secret.get_secret_value()
    forged_token = pyjwt.encode(forged_payload, secret, algorithm="HS256")
    resp = await client.get(
        "/api/admin/auth/me",
        headers={"Authorization": f"Bearer {forged_token}"},
    )
    assert resp.status_code == 401, (
        f"CR-02 regression: non-UUID sub must produce 401, got {resp.status_code} "
        f"with body {resp.text}"
    )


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
