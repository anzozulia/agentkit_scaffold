"""Determinism check for the faker-driven seed (Additive Pitfall A guard).

Strategy: invoke generate_customers + generate_orders TWICE with the same
seed sequence and assert the BUSINESS-IDENTITY fields (names, emails,
statuses, totals, item counts) match byte-for-byte across runs.

What we DO NOT assert: absolute placed_at timestamps. Per Plan 09 SUMMARY
key-decisions §determinism, placed_at is computed as `now - timedelta(...)`
inside generate_orders so wall-clock drift between the two runs makes the
absolute timestamps drift by milliseconds. The DELTAS (gap between orders)
are deterministic, but the ABSOLUTE values are not. Plan 10's note 'hash
status + total_cents ordered by (customer_email, status, total_cents)' lives
inside the order-determinism assertion below.

This test exercises the GENERATORS in isolation. The full DB-level seed
determinism (running `python -m app.seed.run` twice) is verified by
Plan 09's checkpoint:human-verify spot-check.
"""
from __future__ import annotations

import random
import uuid

import pytest
from faker import Faker

from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.product import Product
from app.seed.customers import generate_customers
from app.seed.orders import generate_orders

SEED = 42


def _reset_seeds() -> Faker:
    """Same triple-seed used by app.seed.run.main() (Additive Pitfall A)."""
    fake = Faker(["uk_UA"])
    Faker.seed(SEED)
    fake.seed_instance(SEED)
    random.seed(SEED)
    return fake


@pytest.mark.asyncio
async def test_customer_generator_is_deterministic():
    """Two runs of generate_customers with the same seed produce byte-identical
    name + email sequences (Additive Pitfall A — faker class-seed + instance-seed
    + random.seed all set)."""
    fake = _reset_seeds()
    customers_1 = generate_customers(fake, count=10)
    fake = _reset_seeds()
    customers_2 = generate_customers(fake, count=10)

    # Compare names + emails — the parts that must be deterministic for
    # "rerun seed-crm; demo data identical". UUID id is per-process random
    # and intentionally NOT part of the determinism contract.
    names_1 = [c.name for c in customers_1]
    names_2 = [c.name for c in customers_2]
    emails_1 = [c.email for c in customers_1]
    emails_2 = [c.email for c in customers_2]
    assert names_1 == names_2, f"Names diverged: {names_1[:3]} vs {names_2[:3]}"
    assert emails_1 == emails_2, f"Emails diverged: {emails_1[:3]} vs {emails_2[:3]}"


@pytest.mark.asyncio
async def test_order_generator_is_deterministic():
    """Two runs of generate_orders with the same seed produce byte-identical
    statuses + total_cents + item-count sequences.

    NOTE: placed_at timestamps WILL drift by wall-clock between the two runs
    (each run computes `now - timedelta(...)`), so we DO NOT compare absolute
    timestamps — only the business-identity fields that the seed is required
    to make stable. See Plan 09 SUMMARY decision §determinism.
    """
    # Pre-build product + customer fixtures with deterministic IDs so the
    # generator's random.choice over them is stable.
    fake_a = _reset_seeds()
    customers_a = generate_customers(fake_a, count=5)
    products_a = [
        Product(
            slug=f"p{i}", name=f"P{i}", price_cents=100 * (i + 1),
            in_stock=True, org_id=SINGLE_TENANT_ORG_ID,
        )
        for i in range(5)
    ]
    for i, p in enumerate(products_a):
        p.id = uuid.UUID(int=i + 1)
    for i, c in enumerate(customers_a):
        c.id = uuid.UUID(int=100 + i)
    orders_a = generate_orders(fake_a, customers_a, products_a, count=10)

    fake_b = _reset_seeds()
    customers_b = generate_customers(fake_b, count=5)
    products_b = [
        Product(
            slug=f"p{i}", name=f"P{i}", price_cents=100 * (i + 1),
            in_stock=True, org_id=SINGLE_TENANT_ORG_ID,
        )
        for i in range(5)
    ]
    for i, p in enumerate(products_b):
        p.id = uuid.UUID(int=i + 1)
    for i, c in enumerate(customers_b):
        c.id = uuid.UUID(int=100 + i)
    orders_b = generate_orders(fake_b, customers_b, products_b, count=10)

    statuses_a = [o.status.value for o in orders_a]
    statuses_b = [o.status.value for o in orders_b]
    totals_a = [o.total_cents for o in orders_a]
    totals_b = [o.total_cents for o in orders_b]
    item_counts_a = [len(o.items) for o in orders_a]
    item_counts_b = [len(o.items) for o in orders_b]

    assert statuses_a == statuses_b, f"Statuses diverged: {statuses_a} vs {statuses_b}"
    assert totals_a == totals_b, f"Totals diverged: {totals_a} vs {totals_b}"
    assert item_counts_a == item_counts_b, (
        f"Item counts diverged: {item_counts_a} vs {item_counts_b}"
    )
