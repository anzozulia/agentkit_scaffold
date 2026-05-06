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


# ---- Phase 7.3 lookup-or-create coverage (D-01..D-07 + D-19) ---------------


@pytest.mark.asyncio
async def test_lookup_creates_new_customer_returns_created_true(client, session):
    """D-01 happy create."""
    r = await client.post("/api/customers/lookup", json={"name": "Alice"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["created"] is True
    assert body["customer"]["name"] == "Alice"
    assert body["customer"]["email"] == "alice@demo.local"
    assert "id" in body["customer"]


@pytest.mark.asyncio
async def test_lookup_existing_returns_created_false(client, session):
    """D-02 idempotent — second call resolves to the same customer with created=False."""
    r1 = await client.post("/api/customers/lookup", json={"name": "Alice"})
    assert r1.status_code == 200
    first_id = r1.json()["customer"]["id"]

    r2 = await client.post("/api/customers/lookup", json={"name": "Alice"})
    assert r2.status_code == 200
    body2 = r2.json()
    assert body2["created"] is False
    assert body2["customer"]["id"] == first_id


@pytest.mark.asyncio
async def test_lookup_case_insensitive_match(client, session):
    """D-05 normalization — `alice` ≡ `Alice` ≡ `  ALICE  `."""
    r1 = await client.post("/api/customers/lookup", json={"name": "Alice"})
    assert r1.status_code == 200
    first_id = r1.json()["customer"]["id"]

    for variant in ("alice", "ALICE", "  Alice  ", "alICE"):
        r = await client.post("/api/customers/lookup", json={"name": variant})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["created"] is False, f"variant {variant!r} should match"
        assert body["customer"]["id"] == first_id


@pytest.mark.asyncio
async def test_lookup_email_collision_retries_with_uuid(client, session):
    """D-04 IntegrityError-rollback-retry — pre-seed alice@demo.local then look up Alice."""
    # Pre-seed a customer with a DIFFERENT name but the colliding synthetic email.
    pre = Customer(
        name="Pre-existing alice owner",
        email="alice@demo.local",
        org_id=SINGLE_TENANT_ORG_ID,
    )
    session.add(pre)
    await session.commit()

    r = await client.post("/api/customers/lookup", json={"name": "Alice"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["created"] is True
    assert body["customer"]["name"] == "Alice"
    # Retry email shape: alice-{6 hex chars}@demo.local
    assert body["customer"]["email"].startswith("alice-")
    assert body["customer"]["email"].endswith("@demo.local")
    suffix_part = body["customer"]["email"].removeprefix("alice-").removesuffix("@demo.local")
    assert len(suffix_part) == 6
    assert all(ch in "0123456789abcdef" for ch in suffix_part), (
        f"retry suffix must be 6 hex chars, got {suffix_part!r}"
    )


@pytest.mark.asyncio
async def test_lookup_apostrophe_variants_normalize_identical(client, session):
    """D-19 pre-strip — straight (U+0027), curly right (U+2019), curly left (U+2018)
    all produce alice-obrien@demo.local."""
    variants = [
        "Alice O'Brien",       # straight U+0027
        "Alice O’Brien",  # curly right U+2019
        "Alice O‘Brien",  # curly left U+2018
    ]
    emails = []
    ids = []
    for i, variant in enumerate(variants):
        r = await client.post("/api/customers/lookup", json={"name": variant})
        assert r.status_code == 200, r.text
        body = r.json()
        emails.append(body["customer"]["email"])
        ids.append(body["customer"]["id"])
        # First call creates; subsequent variants normalize to the same row.
        assert body["created"] is (i == 0), (
            f"variant {variant!r} created flag wrong"
        )
    # All three apostrophe shapes produce the same slug-derived email.
    assert emails[0] == "alice-obrien@demo.local"
    assert all(e == "alice-obrien@demo.local" for e in emails), emails
    # And resolve to the same customer row.
    assert all(i == ids[0] for i in ids), ids


@pytest.mark.asyncio
async def test_lookup_rejects_extra_fields_with_422(client, session):
    """Pydantic extra='forbid' — extra keys must 422."""
    r = await client.post(
        "/api/customers/lookup",
        json={"name": "Alice", "rogue_field": "x"},
    )
    assert r.status_code == 422

    r = await client.post("/api/customers/lookup", json={"name": ""})
    assert r.status_code == 422

    r = await client.post("/api/customers/lookup", json={"name": "   "})
    # strip_whitespace=True turns this into "" before length check
    assert r.status_code == 422
