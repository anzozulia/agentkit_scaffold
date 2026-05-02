"""Return generator (~10% of shipped orders → ~5 returns total) per D-09."""
from __future__ import annotations

import random
from datetime import timedelta

from faker import Faker

from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.order import Order, OrderStatus
from app.models.return_ import Return, ReturnStatus
from app.seed.return_reasons import RETURN_REASONS


def generate_returns(fake: Faker, orders: list[Order]) -> list[Return]:
    """~10% of shipped orders → linked Return (~5 returns total for 50 orders)."""
    shipped = [o for o in orders if o.status == OrderStatus.SHIPPED]
    n_returns = max(1, len(shipped) // 10)
    chosen = random.sample(shipped, k=min(n_returns, len(shipped)))
    out: list[Return] = []
    for order in chosen:
        reason = random.choice(RETURN_REASONS)
        # Mostly "opened", a few "approved" / "resolved" for variety
        status = random.choices(
            [ReturnStatus.OPENED, ReturnStatus.APPROVED, ReturnStatus.RESOLVED],
            weights=[60, 25, 15],
        )[0]
        opened_at = order.placed_at + timedelta(days=random.randint(2, 14))
        out.append(Return(
            order_id=order.id,
            reason=reason,
            status=status,
            opened_at=opened_at,
            org_id=SINGLE_TENANT_ORG_ID,
        ))
    return out
