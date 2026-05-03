"""Integration tests for POST /api/admin/auth/login — Plan 06 contract.

Covers:
- 200 with valid creds returns LoginResponse (access_token + expires_at)
- 401 with wrong password (no enumeration vector — same response as unknown email)
- 401 with unknown email
- 422 with malformed body (missing field, extra field due to extra='forbid')
- Email case-insensitivity: login with mixed case matches lowercase-seeded row
"""
from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.passwords import hash_password
from app.persistence.models.admin_user import AdminUser


@pytest.fixture
def admin_creds() -> tuple[str, str]:
    """Synthetic admin credentials for tests — never the real .env values."""
    return ("test-admin@example.com", "test-password-12345")


async def _seed_admin(session: AsyncSession, email: str, plain: str) -> AdminUser:
    """Insert an admin row with the given email + hash. Mirrors Plan 09 upsert
    semantics minus the .lower() (callers control casing for case tests).

    NOTE: We do NOT call session.refresh() — id + created_at are CLIENT-side
    defaults (Python callables on the model column), so they're populated at
    flush time without round-tripping. session.refresh() opens a fresh SELECT
    on the same connection mid-test, which interacts badly with the asyncpg
    pool teardown when the same engine is also used by the FastAPI dep stack
    in client.post() (RuntimeError: Event loop is closed during gc.collect()).
    """
    admin = AdminUser(email=email, password_hash=hash_password(plain))
    session.add(admin)
    await session.commit()
    return admin


@pytest.mark.asyncio
async def test_login_returns_200_with_valid_creds(
    client: AsyncClient, session: AsyncSession, admin_creds: tuple[str, str]
) -> None:
    """Valid email + password → 200 with access_token + expires_at."""
    email, password = admin_creds
    await _seed_admin(session, email, password)
    resp = await client.post(
        "/api/admin/auth/login", json={"email": email, "password": password}
    )
    assert resp.status_code == 200, f"unexpected: {resp.status_code} body={resp.text}"
    body = resp.json()
    assert "access_token" in body
    assert "expires_at" in body
    assert isinstance(body["access_token"], str)
    assert isinstance(body["expires_at"], int)
    assert body["access_token"]  # non-empty
    # AdminMeResponse-like shape assertion: NO password_hash in response.
    assert "password_hash" not in body


@pytest.mark.asyncio
async def test_login_returns_401_on_wrong_password(
    client: AsyncClient, session: AsyncSession, admin_creds: tuple[str, str]
) -> None:
    """Wrong password → 401 (no enumeration; same response as unknown email)."""
    email, password = admin_creds
    await _seed_admin(session, email, password)
    resp = await client.post(
        "/api/admin/auth/login",
        json={"email": email, "password": "wrong-password"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_login_returns_401_on_unknown_email(client: AsyncClient) -> None:
    """Unknown email → 401 (same response as wrong password — no enum)."""
    resp = await client.post(
        "/api/admin/auth/login",
        json={"email": "nobody@example.com", "password": "any-password"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_login_returns_422_on_malformed_body(client: AsyncClient) -> None:
    """Missing password field → 422 (Pydantic validation; extra='forbid')."""
    resp = await client.post(
        "/api/admin/auth/login", json={"email": "x@y.z"}
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_login_returns_422_on_extra_field(client: AsyncClient) -> None:
    """Extra field beyond LoginRequest → 422 (extra='forbid' Plan 06 contract)."""
    resp = await client.post(
        "/api/admin/auth/login",
        json={
            "email": "x@y.z",
            "password": "p",
            "remember_me": True,  # not in LoginRequest
        },
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_login_email_is_case_insensitive(
    client: AsyncClient, session: AsyncSession, admin_creds: tuple[str, str]
) -> None:
    """Plan 06 normalizes body.email.lower() before lookup. Seeded row has
    lowercase email; login with mixed case still matches.
    """
    _, password = admin_creds
    # Seed with all-lowercase (matches Plan 09's .lower() pattern).
    await _seed_admin(session, "lower-only@example.com", password)
    # Login with mixed case — Plan 06 lowercases body.email before SELECT.
    resp = await client.post(
        "/api/admin/auth/login",
        json={"email": "Lower-Only@Example.COM", "password": password},
    )
    assert resp.status_code == 200, f"case-insensitive lookup failed: {resp.text}"
