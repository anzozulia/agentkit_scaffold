"""Endpoint smoke for /api/returns (CRM-05, D-09)."""
from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.customer import Customer
from app.models.order import Order, OrderItem, OrderStatus
from app.models.product import Product


async def _make_shipped_order(session, slug: str = "ret-test"):
    """Helper — create a SHIPPED order ready to receive a Return."""
    cust = Customer(name="X", email=f"{slug}@example.com", org_id=SINGLE_TENANT_ORG_ID)
    prod = Product(slug=slug, name="P", price_cents=100, in_stock=True,
                   org_id=SINGLE_TENANT_ORG_ID)
    session.add_all([cust, prod])
    await session.flush()
    order = Order(
        customer_id=cust.id, customer_name=cust.name, customer_email=cust.email,
        status=OrderStatus.SHIPPED, total_cents=100,
        placed_at=datetime.now(UTC),
        org_id=SINGLE_TENANT_ORG_ID,
        items=[OrderItem(
            product_id=prod.id, product_slug=slug, product_name="P",
            quantity=1, price_cents_snapshot=100,
            org_id=SINGLE_TENANT_ORG_ID,
        )],
    )
    session.add(order)
    await session.commit()
    return order


@pytest.mark.asyncio
async def test_create_return_happy_path(client, session):
    order = await _make_shipped_order(session)
    r = await client.post("/api/returns", json={
        "order_id": str(order.id),
        "reason": "Damaged packaging",
    })
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "opened"
    assert body["reason"] == "Damaged packaging"
    assert body["order_id"] == str(order.id)


@pytest.mark.asyncio
async def test_create_return_404_missing_order(client):
    r = await client.post("/api/returns", json={
        "order_id": "00000000-0000-0000-0000-000000000999",
        "reason": "test",
    })
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_create_return_409_when_one_exists(client, session):
    """D-09: only one Return per Order in v1."""
    order = await _make_shipped_order(session, slug="dup-test")
    # First return — succeeds.
    r1 = await client.post("/api/returns", json={"order_id": str(order.id), "reason": "first"})
    assert r1.status_code == 201
    # Second return — 409.
    r2 = await client.post("/api/returns", json={"order_id": str(order.id), "reason": "second"})
    assert r2.status_code == 409
    assert "already exists" in r2.json()["detail"].lower()


@pytest.mark.asyncio
async def test_get_return_404(client):
    r = await client.get("/api/returns/00000000-0000-0000-0000-000000000999")
    assert r.status_code == 404
