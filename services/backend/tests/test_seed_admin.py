"""Integration tests for app.seed.admin.upsert_admin (Plan 09 — D-02 + D-03 + T-03-09-07).

Covers:
- D-02 idempotency: fresh DB → upsert_admin → 1 row; re-run → still 1 row
- D-02 re-hash: password_hash CHANGES on every call (argon2 random salt)
- D-02 id stability: re-running upsert_admin does NOT mint a new uuid (UPDATE not INSERT)
- T-03-09-07 cross-plan invariant: upsert lowercases email BEFORE SELECT and INSERT
- ADR 0001: org_id default = SINGLE_TENANT_ORG_ID applies on the seeded row
- argon2id hash format
"""
from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.admin_user import AdminUser
from app.seed.admin import upsert_admin
from app.settings import Settings


def _make_settings(email: str, password: str = "test-pw-12345") -> Settings:
    """Build a Settings instance for upsert_admin (no .env reads, deterministic).

    Phase 4 (D-12) added chatkit_domain_key + user_session_secret to required fields.
    Phase 5 (D-15) added crm_base_url. All required fields are populated here so
    Settings(_env_file=None, ...) constructs even when the host has no env vars set.
    """
    kwargs: dict[str, Any] = {
        "backend_database_url": "postgresql+asyncpg://u:p@host:5432/db",
        "jwt_secret": "test-jwt-secret",
        "jwt_ttl_seconds": "43200",
        "admin_email": email,
        "admin_password": password,
        "openai_api_key": "sk-test-key",
        "environment": "development",
        # Phase 4 (D-12) — required SecretStr fields.
        "chatkit_domain_key": "domain_pk_local_dev",
        "user_session_secret": "user-session-secret-change-me",
        # Phase 5 (D-15) — required HttpUrl.
        "crm_base_url": "http://crm:8000",
    }
    return Settings(_env_file=None, **kwargs)  # type: ignore[call-arg]


@pytest.mark.asyncio
async def test_upsert_admin_inserts_one_row_on_fresh_db(session: AsyncSession) -> None:
    """Fresh DB → upsert_admin → exactly one admin row with the seeded email (lowercased).

    D-02 + ADR 0001 + argon2id hash format check rolled into one fresh-insert smoke.
    """
    settings = _make_settings("admin@example.com")
    await upsert_admin(session, settings)
    await session.commit()

    rows = (await session.execute(select(AdminUser))).scalars().all()
    assert len(rows) == 1
    assert rows[0].email == "admin@example.com"
    # ADR 0001: org_id default applies on INSERT.
    assert rows[0].org_id == SINGLE_TENANT_ORG_ID
    # argon2id hash format.
    assert rows[0].password_hash.startswith("$argon2id$")


@pytest.mark.asyncio
async def test_upsert_admin_is_idempotent(session: AsyncSession) -> None:
    """D-02: re-running upsert_admin keeps row count at 1; password_hash CHANGES; id STABLE."""
    settings = _make_settings("idempotent@example.com")
    await upsert_admin(session, settings)
    await session.commit()
    rows_after_first = (await session.execute(select(AdminUser))).scalars().all()
    assert len(rows_after_first) == 1
    hash_before = rows_after_first[0].password_hash
    id_before = rows_after_first[0].id

    # Second seed.
    await upsert_admin(session, settings)
    await session.commit()
    rows_after_second = (await session.execute(select(AdminUser))).scalars().all()
    assert len(rows_after_second) == 1, "duplicate row created on re-seed"
    hash_after = rows_after_second[0].password_hash
    id_after = rows_after_second[0].id

    # D-02: re-hash on every call (argon2 random salt → different hash).
    assert hash_before != hash_after, "password_hash unchanged on re-seed"
    # D-02: UPDATE not INSERT (id stable).
    assert id_before == id_after, "id changed on re-seed (would be INSERT, not UPDATE)"


@pytest.mark.asyncio
async def test_upsert_admin_lowercases_email_t_03_09_07(session: AsyncSession) -> None:
    """T-03-09-07 cross-plan invariant: upsert_admin lowercases settings.admin_email
    BEFORE both SELECT and INSERT. Without this, .env containing
    ADMIN_EMAIL=Admin@Example.COM would seed a mixed-case row that Plan 06 login
    (which lowercases body.email) cannot find.
    """
    settings = _make_settings("MixedCase@Example.COM")
    await upsert_admin(session, settings)
    await session.commit()

    rows = (await session.execute(select(AdminUser))).scalars().all()
    assert len(rows) == 1
    # The seeded email column MUST be the lowercased form, NOT the .env literal.
    assert rows[0].email == "mixedcase@example.com", (
        f"T-03-09-07 cross-plan invariant violated: seeded email is "
        f"{rows[0].email!r}, expected 'mixedcase@example.com' (settings.admin_email.lower())"
    )
    # Verify the lockstep with Plan 06: settings.admin_email.lower() == seeded email.
    assert rows[0].email == settings.admin_email.lower()


@pytest.mark.asyncio
async def test_upsert_admin_d_03_orphan_rows_not_gc_d(session: AsyncSession) -> None:
    """D-03: changing ADMIN_EMAIL produces a NEW row; old row stays as orphan.

    Documented as expected v1 behaviour (v2 admin-management UI owns cleanup).
    This test pins the documented behaviour so a future change is intentional.
    """
    # First seed.
    await upsert_admin(session, _make_settings("first@example.com"))
    await session.commit()
    # Second seed with DIFFERENT email.
    await upsert_admin(session, _make_settings("second@example.com"))
    await session.commit()

    rows = (await session.execute(select(AdminUser).order_by(AdminUser.email))).scalars().all()
    assert len(rows) == 2, f"D-03 violated: expected 2 rows after email change, got {len(rows)}"
    emails = sorted(r.email for r in rows)
    assert emails == ["first@example.com", "second@example.com"]
