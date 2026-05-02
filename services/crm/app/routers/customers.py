"""/api/customers router — D-02 read-only customer detail."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.db import SessionDep
from app.models.customer import Customer
from app.schemas.customers import CustomerRead

router = APIRouter(prefix="/customers", tags=["customers"])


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
