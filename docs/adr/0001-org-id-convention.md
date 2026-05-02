# ADR 0001: `org_id` on Every Persistence Model

- **Status:** Accepted
- **Date:** 2026-05-02
- **Deciders:** Project lead (Anton)
- **Consulted:** Research synthesis — Pitfall #13 (`PITFALLS.md`)
- **Phase:** Foundation (Phase 1) — convention; first enforcement in Phase 3 (BEND-03)

## Context

This scaffold is single-tenant by design (PROJECT.md §6 / kickoff §6). Commercial forks
sometimes need multi-tenancy (different end-customer organisations sharing one deployment).
A scaffold that *omits* a tenant column ships with implicit "single-tenant forever" coupling:
adding multi-tenancy later means a `ALTER TABLE … ADD COLUMN org_id` migration on every
table plus a backfill plus updating every query — a forklift on commercial forks
(Pitfall #13).

## Decision

Every persistence model in `services/backend/` (and `services/crm/` if it persists tenant-
scoped data — currently no, since CRM is dummy demo data) carries a non-null `org_id`
column with a single-tenant default value.

### Column shape (SQLAlchemy 2.0 typed mapped style)

```python
import uuid
from sqlalchemy import Index
from sqlalchemy.orm import Mapped, mapped_column

class SomeModel(Base):
    __tablename__ = "some_table"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False,
        default=uuid.UUID("00000000-0000-0000-0000-000000000001"),  # the single-tenant sentinel
        index=True,
    )
    # ... other columns

    __table_args__ = (
        Index("ix_some_table_org_id_id", "org_id", "id"),  # composite for tenant-scoped lookups
    )
```

### Defaults

- **Type:** `uuid.UUID` (matches the rest of the model PKs; avoids string typo classes).
- **Default value:** `00000000-0000-0000-0000-000000000001` — the single-tenant sentinel.
  All v1 rows carry this value. Documented in `services/backend/app/persistence/base.py`
  as `SINGLE_TENANT_ORG_ID`.
- **Index:** Standalone `index=True` for `org_id` (every multi-tenant query filters on it)
  AND a composite `(org_id, id)` index when the model is queried by id within a tenant.

### Repository / query convention

All queries scope by `org_id` even in v1, where the value is always
`SINGLE_TENANT_ORG_ID`. This costs nothing in v1 and means commercial forks layering
multi-tenancy don't have to audit every query — they swap the constant for a
request-scoped value injected via a FastAPI dependency.

## Consequences

### Positive

- **Multi-tenancy in a fork = one column-default change + one dependency-injection swap**, not
  a schema migration. The scaffold's claim of "fork-friendly single-tenant" is mechanically true.
- **Indexes are sized for multi-tenant cardinality from day one** — no surprise query plan
  regression when a fork adds tenants.
- **`PersistRunHooks` (Phase 5) reads `org_id` from the request context generically** — no per-
  table special-casing.

### Negative / costs

- ~16 bytes per row of overhead (UUID column). Negligible for the scale this scaffold ships at.
- Every test fixture has to set `org_id` (default handles this for non-fixture data).

### Out of scope

- Row-level security policies in Postgres — a Phase-2-of-fork concern, not v1.
- A `Tenant` table itself — single-tenant scaffold, so no parent table; just the sentinel value.
- Multi-tenant Prometheus labels — explicit v2 deferral (TENT-03).

## Alternatives considered

- **Omit the column; add it later in a fork.** Rejected — Pitfall #13 documents this as
  the single highest-blast-radius posture mistake for fork-friendly scaffolds.
- **Use `tenant_id` instead of `org_id`.** Equivalent functionality. `org_id` chosen for
  alignment with prior commercial OpenAI engagements where "organisation" is the customer
  term. Document if a fork prefers `tenant_id`.
- **String column instead of UUID.** Rejected — UUIDs match the rest of the PK shape and
  prevent typo classes during fork audit.

## Migration pattern for forks layering multi-tenancy

1. Replace the `SINGLE_TENANT_ORG_ID` constant in `app/persistence/base.py` with a
   request-scoped FastAPI dependency that returns the tenant UUID from the auth context.
2. Add a `Tenant` table with the parent constraint.
3. Backfill existing rows from `SINGLE_TENANT_ORG_ID` to whichever tenant the existing
   data belongs to (often a no-op — fresh deployment per customer).
4. Switch model `org_id` defaults from `SINGLE_TENANT_ORG_ID` to the request dep.

No schema change. No table-rewrite migration. That's the value.
