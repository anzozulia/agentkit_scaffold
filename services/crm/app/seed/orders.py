"""Order generator with business-hours clustering + status mix + outliers (D-06 / Pitfall #17).

Pitfall #17 (fake-looking seed) is mitigated by:
1. Status distribution biased to realistic e-commerce ratios (10/25/50/5/10).
2. Business-hours clustering (Mon-Fri 9-19 UTC+2 with weekday peak weights).
3. Two deliberate outliers (3-week-old shipped + same-day cancelled) so the demo
   doesn't look uniform / bot-generated.
"""
from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta, timezone

from faker import Faker

from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.customer import Customer
from app.models.order import Order, OrderItem, OrderStatus
from app.models.product import Product

# D-06: 10% pending, 25% confirmed, 50% shipped, 5% cancelled, 10% delivered
STATUS_DISTRIBUTION = (
    [OrderStatus.PENDING] * 10
    + [OrderStatus.CONFIRMED] * 25
    + [OrderStatus.SHIPPED] * 50
    + [OrderStatus.CANCELLED] * 5
    + [OrderStatus.DELIVERED] * 10
)


def _cluster_business_hours(now: datetime, days_back: int) -> datetime:
    """Sample a timestamp in the last `days_back` days, clustered into Mon-Fri 9-19 UTC+2.

    Weekends contribute ~25% as much traffic as weekdays.
    """
    while True:
        days = random.randint(0, days_back)
        candidate_date = (now - timedelta(days=days)).date()
        weekday = candidate_date.weekday()  # Mon=0 ... Sun=6
        if weekday >= 5:  # weekend
            if random.random() > 0.25:  # accept only 25% of weekend candidates
                continue
        # Hour: business cluster 9-19 (peak 11-15).
        # WR-07: range(9, 20) is hours [9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19] —
        # the indented peak at 11-15 lives at indices 2..6, so weight those at 5
        # and ramp down on either side. (Old weights peaked at indices 4-5 = hours
        # 13-14 only, which mismatched the docstring above.)
        if random.random() < 0.7:
            hour = random.choices(
                range(9, 20),
                weights=[1, 2, 5, 5, 5, 5, 5, 3, 2, 2, 1],
            )[0]
        else:
            hour = random.randint(0, 23)  # off-hour scatter
        minute = random.randint(0, 59)
        # UTC+2 → subtract 2 to convert to UTC
        local_naive = datetime.combine(candidate_date, datetime.min.time()).replace(
            hour=hour, minute=minute, tzinfo=timezone(timedelta(hours=2)),
        )
        return local_naive.astimezone(UTC)


def generate_orders(
    fake: Faker, customers: list[Customer], products: list[Product], count: int,
) -> list[Order]:
    """Generate `count` orders with business-hours clustering, status mix, outliers."""
    out: list[Order] = []
    now = datetime.now(UTC)
    for i in range(count):
        cust = random.choice(customers)
        # 1-4 items per order
        n_items = random.choices([1, 2, 3, 4], weights=[40, 30, 20, 10])[0]
        chosen = random.sample(products, k=min(n_items, len(products)))
        items: list[OrderItem] = []
        total = 0
        for prod in chosen:
            qty = random.choices([1, 2, 3], weights=[70, 25, 5])[0]
            snap = prod.discount_cents if prod.discount_cents is not None else prod.price_cents
            items.append(OrderItem(
                product_id=prod.id,
                product_slug=prod.slug,
                product_name=prod.name,       # quick-260517-tmj snapshot
                quantity=qty,
                price_cents_snapshot=snap,
                # ADR 0001: denormalised from parent Order at insert time
                org_id=SINGLE_TENANT_ORG_ID,
            ))
            total += snap * qty

        status = random.choice(STATUS_DISTRIBUTION)
        placed_at = _cluster_business_hours(now, days_back=30)

        # Two deliberate outliers (D-06 / Pitfall #17 — adds polish to the seed
        # so the demo doesn't look uniform / bot-generated).
        if i == 0:
            status = OrderStatus.SHIPPED
            placed_at = now - timedelta(days=21, hours=4)  # 3-week-old shipped
        elif i == 1:
            status = OrderStatus.CANCELLED
            # CR-01: Always in the past, never in the future. `now.replace(hour=...)` is a
            # logical contradiction (future-dated cancellation) when seeder runs before the
            # replaced hour, AND drifts non-deterministically across runs because seconds /
            # microseconds inherit from the current wall-clock. Anchor to a fixed offset
            # from `now` so the outlier is the same shape regardless of seed-run wall-clock.
            placed_at = now - timedelta(hours=4, minutes=30)  # ~today, several hours ago

        out.append(Order(
            customer_id=cust.id,
            customer_name=cust.name,      # D-02 denormalised snapshot
            customer_email=cust.email,    # D-02 denormalised snapshot
            status=status,
            total_cents=total,
            placed_at=placed_at,
            org_id=SINGLE_TENANT_ORG_ID,
            items=items,
        ))
    return out
