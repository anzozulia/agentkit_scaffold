"""Customer generator using Faker(['uk_UA']) for Ukrainian-flavoured names (D-06).

Additive Pitfall H: faker.unique.email() can raise UniquenessException once the
combinatorial space is exhausted. With ~18 customers and the uk_UA locale this is
practically impossible, but the try/except + Faker-driven fallback keeps the
seeder graceful on locale changes WITHOUT breaking the determinism contract
(Additive Pitfall A) — the fallback uses fake.pystr, which is driven by the
seeded RNG, so two `make seed-crm` runs still produce byte-identical emails.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from faker import Faker

from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.customer import Customer


def generate_customers(fake: Faker, count: int) -> list[Customer]:
    """~15-20 customers with Ukrainian names, varied created_at."""
    out: list[Customer] = []
    now = datetime.now(UTC)
    for _ in range(count):
        # Ukrainian first + last name from uk_UA locale
        name = fake.name()              # e.g. "Олена Мельник"
        # Email — deterministic for a given seed; safety net (Additive Pitfall H).
        # CR-03: the fallback MUST also be deterministic. uuid.uuid4 is cryptographically
        # random and ignores random.seed / Faker.seed, so a uniqueness exhaustion would
        # silently break the byte-for-byte determinism contract (Additive Pitfall A).
        # `fake.pystr` is driven by Faker's seeded RNG and round-trips through that
        # contract, so the fallback stays stable across reruns of `make seed-crm`.
        try:
            email = fake.unique.email()
        except Exception:
            email = f"customer-{fake.pystr(min_chars=8, max_chars=8).lower()}@demo.local"
        # created_at jittered across the last 60 days (so not all customers are recent)
        created_at = now - timedelta(
            days=fake.pyint(min_value=0, max_value=60),
            hours=fake.pyint(min_value=0, max_value=23),
        )
        out.append(Customer(
            name=name,
            email=email,
            created_at=created_at,
            org_id=SINGLE_TENANT_ORG_ID,
        ))
    return out
