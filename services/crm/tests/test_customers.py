"""Endpoint smoke for /api/customers (D-02 read + D-01..D-07 + D-19 lookup-or-create)."""
from __future__ import annotations

import pytest

from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.customer import Customer

# ---- existing read coverage (DO NOT MODIFY) -------------------------------


@pytest.mark.asyncio
async def test_get_customer_404(client):
    r = await client.get("/api/customers/00000000-0000-0000-0000-000000000999")
    assert r.status_code == 404
    assert "not found" in r.json()["detail"].lower()


@pytest.mark.asyncio
async def test_get_customer_happy_path(client, session):
    cust = Customer(name="Олена", email="olena@example.com", org_id=SINGLE_TENANT_ORG_ID)
    session.add(cust)
    await session.commit()

    r = await client.get(f"/api/customers/{cust.id}")
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "Олена"
    assert body["email"] == "olena@example.com"


# ---- Phase 7.3 lookup-or-create scaffolds (filled in Task 2) ---------------


@pytest.mark.asyncio
async def test_lookup_creates_new_customer_returns_created_true(client, session):
    """D-01 happy create — populated in Task 2 of plan 07.3-01."""
    pytest.skip("Wave 0 stub - populated in plan 07.3-01 Task 2")


@pytest.mark.asyncio
async def test_lookup_existing_returns_created_false(client, session):
    """D-02 idempotent — populated in Task 2 of plan 07.3-01."""
    pytest.skip("Wave 0 stub - populated in plan 07.3-01 Task 2")


@pytest.mark.asyncio
async def test_lookup_case_insensitive_match(client, session):
    """D-05 normalization — populated in Task 2 of plan 07.3-01."""
    pytest.skip("Wave 0 stub - populated in plan 07.3-01 Task 2")


@pytest.mark.asyncio
async def test_lookup_email_collision_retries_with_uuid(client, session):
    """D-04 IntegrityError-rollback-retry — populated in Task 2 of plan 07.3-01."""
    pytest.skip("Wave 0 stub - populated in plan 07.3-01 Task 2")


@pytest.mark.asyncio
async def test_lookup_apostrophe_variants_normalize_identical(client, session):
    """D-19 pre-strip three apostrophe codepoints — populated in Task 2 of plan 07.3-01."""
    pytest.skip("Wave 0 stub - populated in plan 07.3-01 Task 2")


@pytest.mark.asyncio
async def test_lookup_rejects_extra_fields_with_422(client, session):
    """Pydantic extra='forbid' — populated in Task 2 of plan 07.3-01."""
    pytest.skip("Wave 0 stub - populated in plan 07.3-01 Task 2")
