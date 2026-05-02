"""Endpoint smoke + Cyrillic round-trip for /api/products (CRM-03)."""
from __future__ import annotations

import pytest

from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.product import Product


@pytest.mark.asyncio
async def test_list_products_empty(client):
    r = await client.get("/api/products")
    assert r.status_code == 200
    body = r.json()
    assert body == {"items": [], "total": 0, "limit": 20, "offset": 0}


@pytest.mark.asyncio
async def test_get_product_404(client):
    r = await client.get("/api/products/no-such-product")
    assert r.status_code == 404
    assert "not found" in r.json()["detail"].lower()


@pytest.mark.asyncio
async def test_list_products_with_filters(client, session):
    session.add_all([
        Product(slug="apple", name="Яблуко", price_cents=1000, in_stock=True,
                org_id=SINGLE_TENANT_ORG_ID),
        Product(slug="orange-out", name="Апельсин", price_cents=2000, in_stock=False,
                org_id=SINGLE_TENANT_ORG_ID),
        Product(slug="banana", name="Банан", price_cents=500, in_stock=True,
                org_id=SINGLE_TENANT_ORG_ID),
    ])
    await session.commit()

    # in_stock filter
    r = await client.get("/api/products?in_stock=true")
    assert r.status_code == 200
    items = r.json()["items"]
    assert {it["slug"] for it in items} == {"apple", "banana"}

    # max_price filter
    r = await client.get("/api/products?max_price_cents=1500")
    assert {it["slug"] for it in r.json()["items"]} == {"apple", "banana"}

    # q free-text (ILIKE on Cyrillic name)
    r = await client.get("/api/products?q=Апельсин")
    assert {it["slug"] for it in r.json()["items"]} == {"orange-out"}

    # Limit cap (Query(le=100)):
    r = await client.get("/api/products?limit=200")
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_cyrillic_round_trip(client, session):
    """Pitfall F: UTF-8 round-trips through DB → JSON correctly."""
    session.add(Product(slug="test", name="Плиточка з матчею", price_cents=8000,
                        in_stock=True, org_id=SINGLE_TENANT_ORG_ID))
    await session.commit()
    r = await client.get("/api/products/test")
    assert r.status_code == 200
    assert r.json()["name"] == "Плиточка з матчею"
