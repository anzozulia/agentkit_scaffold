"""/api/customers router — D-02 read + D-01..D-07 + D-19 lookup-or-create."""
from __future__ import annotations

import re
import uuid

from fastapi import APIRouter, HTTPException
from slugify import slugify
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db import SessionDep
from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.customer import Customer
from app.schemas.customers import (
    CustomerLookupRequest,
    CustomerLookupResponse,
    CustomerRead,
)

router = APIRouter(prefix="/customers", tags=["customers"])


# ---- helpers (D-05 + D-19) ------------------------------------------------


# D-19 (post-research amendment): python-slugify==8.0.4 produces 'alice-o-brien'
# for the straight ASCII apostrophe (U+0027) and 'alice-obrien' for the curly
# variants (U+2018 / U+2019) — see RESEARCH §"Pitfall 1". Pre-stripping ALL
# three apostrophe codepoints unifies behaviour and matches the D-03 example.
_APOSTROPHE_RE = re.compile(r"['’‘]")


def _slug_email(name: str) -> str:
    """D-03 + D-19: derive a deterministic synthetic demo email from the name."""
    cleaned = _APOSTROPHE_RE.sub("", name)
    return f"{slugify(cleaned)}@demo.local"


def _normalize_name(raw: str) -> str:
    """D-05 + D-19: trim + Unicode casefold + collapse internal whitespace +
    pre-strip apostrophes (U+0027 / U+2019 / U+2018).

    Apostrophe pre-strip is required so that ``Alice O'Brien`` (straight),
    ``Alice O’Brien`` (curly right) and ``Alice O‘Brien`` (curly
    left) all resolve to the same customer row — matching the locked D-19
    behaviour that the slug-derived synthetic email
    (``alice-obrien@demo.local``) is also stable across the three
    apostrophe codepoints. Without this, the second variant would fail the
    normalized-name match, attempt to insert a row with the colliding
    email, and round-trip through the D-04 retry path — producing a new
    customer with a UUID-suffixed email instead of the idempotent return
    the must-haves require.
    """
    return re.sub(r"\s+", " ", _APOSTROPHE_RE.sub("", raw).strip().casefold())


# ---- endpoints ------------------------------------------------------------


@router.get("/{customer_id}", response_model=CustomerRead)
async def get_customer(customer_id: uuid.UUID, session: SessionDep) -> CustomerRead:
    """Get a single customer by id.

    Read-only — Phase 7 admin uses this for the conversation-info card.
    """
    customer = (await session.execute(
        select(Customer).where(Customer.id == customer_id),
    )).scalar_one_or_none()
    if customer is None:
        raise HTTPException(404, f"Customer {customer_id} not found")
    return CustomerRead.model_validate(customer)


@router.post("/lookup", response_model=CustomerLookupResponse)
async def lookup_or_create_customer(
    body: CustomerLookupRequest,
    session: SessionDep,
) -> CustomerLookupResponse:
    """D-01 / D-02: idempotent lookup-or-create by normalized name.

    Always returns 200; ``created`` distinguishes new from returning users.
    On unique-violation on the synthetic email, retries once with a 6-char
    UUID suffix (D-04). ADR 0001: every SELECT filters by org_id (defence-in-
    depth even though the demo is single-tenant).
    """
    norm = _normalize_name(body.name)

    # D-05 + D-06: SELECT-and-filter in Python. Tie-break: oldest created_at
    # wins (D-06). Volume is small enough in v1 demo for this; Phase 8 may
    # add a generated normalized_name column + functional index.
    rows = (await session.execute(
        select(Customer)
        .where(Customer.org_id == SINGLE_TENANT_ORG_ID)
        .order_by(Customer.created_at.asc())
    )).scalars().all()
    for c in rows:
        if _normalize_name(c.name) == norm:
            return CustomerLookupResponse(
                customer=CustomerRead.model_validate(c),
                created=False,
            )

    # No match — create.
    email = _slug_email(body.name)
    customer = Customer(name=body.name, email=email)
    session.add(customer)
    try:
        await session.flush()  # surface IntegrityError before commit
    except IntegrityError:
        # D-04: bounded single retry. RESEARCH §Pitfall 3 — explicit rollback
        # is required before any further query in async SQLAlchemy 2.0; the
        # outer SessionDep also rolls back on exception, but we need the
        # transaction clean BEFORE the retry flush runs.
        await session.rollback()
        suffix = uuid.uuid4().hex[:6]
        retry_cleaned = _APOSTROPHE_RE.sub("", body.name)
        retry_email = f"{slugify(retry_cleaned)}-{suffix}@demo.local"
        customer = Customer(name=body.name, email=retry_email)
        session.add(customer)
        try:
            await session.flush()
        except IntegrityError as exc:
            # WR-08: second-collision path. The 6-hex-char suffix gives ~16M
            # possible retry emails per name, so a back-to-back collision is
            # astronomically unlikely in practice — but propagating the raw
            # IntegrityError lands as a FastAPI 500 on the CRM, which the
            # backend-side /api/chatkit/session handler sees as
            # httpx.HTTPStatusError and (after BL-01) maps to 503 anyway.
            # Surface 503 directly here so the contract is documented at
            # the point of failure and the CRM-side error rows in logs
            # carry the right severity (transient unavailable, not server
            # bug). Also issue a rollback so SessionDep's outer
            # cleanup does not see a half-committed transaction.
            await session.rollback()
            raise HTTPException(
                status_code=503,
                detail="Identity service unavailable; retry",
            ) from exc

    return CustomerLookupResponse(
        customer=CustomerRead.model_validate(customer),
        created=True,
    )
