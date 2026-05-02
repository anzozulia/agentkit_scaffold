"""Endpoint smoke for /api/customers (D-02 read-only)."""
from __future__ import annotations

import pytest

from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.customer import Customer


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
