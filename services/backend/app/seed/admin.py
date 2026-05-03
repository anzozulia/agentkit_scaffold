"""Admin seed function — D-02 upsert by email key, re-hash on every call.

Function-shape analog: the CRM customers seeder (function shape only;
this is a SINGLE-ROW upsert, not bulk Faker-driven generation).

D-02 IDEMPOTENCY
================
upsert_admin reads ADMIN_EMAIL + ADMIN_PASSWORD from settings (.env), normalises
the email to lowercase (cross-plan invariant with Plan 06 login), re-hashes the
password with argon2-cffi (random salt -> different hash every call), then:
  - SELECT existing row by lowercased email
  - If found:   UPDATE password_hash on that row (id, created timestamp, org_id stay)
  - If missing: INSERT new row with the lowercased email (org_id default =
                SINGLE_TENANT_ORG_ID applies)

Re-hashing on every call is intentional. The rotation story (FORK_CHECKLIST §2)
is mechanical: `vim .env && make seed-admin`. Argon2's random salt means every
call produces a different hash on the row, even if ADMIN_PASSWORD is unchanged —
that's the proof in the integration test that the upsert path actually wrote.

T-03-09-07 EMAIL CASE NORMALISATION (CROSS-PLAN INVARIANT WITH PLAN 06 LOGIN)
============================================================================
The AdminUser email column is `String(255), unique=True` — case-sensitive in
Postgres by default. Plan 06 login normalises the request body email to
lowercase before the DB lookup. If this seed inserted `Admin@demo.local` raw
(the .env literal), login (which lowercases) would SELECT for `admin@demo.local`
and find nothing -> 401. We close the loop by lowercasing here too. The .env
value is the operator's source of truth; we normalise BEFORE both SELECT and
INSERT. Plan 10 test_seed_admin asserts the seeded email column equals the
lowercased ADMIN_EMAIL.

D-03 ORPHAN ROWS NOT GC'D
=========================
If a developer changes ADMIN_EMAIL in .env and runs `make seed-admin` again,
the OLD row (matching the previous email) stays in the table; this function
creates a NEW row matching the new email. Documented as expected v1 behaviour.
The v2 admin-management UI (FUT-03) will own orphan cleanup. Out of scope here.

Cross-plan boundaries
=====================
- Plan 06 router owns the post-login bookkeeping update; the seed is NOT a login
  and never touches that column.
- The caller (run.py) owns the transaction commit; this function only mutates
  the in-memory session.
- The argon2 hasher wrapper from app.auth.passwords (Plan 05) is the only
  consumer of the plaintext.

Security
========
This function NEVER logs the plaintext password or the argon2 hash. The only
print line is `[seed-admin] {inserted|updated}: {email}` — email only.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.passwords import hash_password
from app.persistence.models.admin_user import AdminUser
from app.settings import Settings


async def upsert_admin(session: AsyncSession, settings: Settings) -> AdminUser:
    """Upsert single admin row keyed by the lowercased ADMIN_EMAIL (D-02 + T-03-09-07).

    Args:
        session: An open AsyncSession. The caller commits the transaction
            (mirrors the CRM seed module's commit-at-end pattern).
        settings: Pydantic Settings instance — reads admin_email + admin_password.

    Returns:
        The AdminUser row (existing-and-updated or newly-inserted).
    """
    # T-03-09-07 cross-plan invariant: lowercase BEFORE both SELECT and INSERT.
    # Plan 06 login also lowercases the request body email before the lookup.
    # Without this lockstep, a .env containing `ADMIN_EMAIL=Admin@demo.local`
    # would seed a mixed-case row that login (which lowercases) cannot find ->
    # permanent 401.
    email = settings.admin_email.lower()
    plain_password = settings.admin_password.get_secret_value()
    new_hash = hash_password(plain_password)

    # SELECT existing row by lowercased email (canonical SQLAlchemy 2.0 async
    # pattern; matches the row-may-or-may-not-exist idiom used in the CRM
    # routers).
    stmt = select(AdminUser).where(AdminUser.email == email)
    result = await session.execute(stmt)
    existing: AdminUser | None = result.scalar_one_or_none()

    if existing is not None:
        # UPDATE password_hash only — D-02. id, created timestamp, org_id stay
        # unchanged.
        existing.password_hash = new_hash
        # D-09: the bookkeeping login timestamp is NOT updated here (the login
        # flow updates it; seed is not a login). Plan 06 router owns that
        # column.
        print(f"[seed-admin] updated: {email}")
        return existing

    # INSERT new row with the lowercased email — org_id default =
    # SINGLE_TENANT_ORG_ID applies (column default in the AdminUser model per
    # ADR 0001). The created timestamp default applies too. The id default
    # (uuid.uuid4) applies.
    new_admin = AdminUser(email=email, password_hash=new_hash)
    session.add(new_admin)
    print(f"[seed-admin] inserted: {email}")
    return new_admin
