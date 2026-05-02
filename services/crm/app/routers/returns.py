"""/api/returns router — CRM-05 return endpoints.

D-09: per-order returns in v1; POST 409 if a Return already exists for this order
(both router-level early-return AND DB-level UNIQUE constraint on order_id).
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.db import SessionDep
from app.models.order import Order
from app.models.return_ import Return, ReturnStatus
from app.schemas.returns import ReturnCreate, ReturnRead

router = APIRouter(prefix="/returns", tags=["returns"])


@router.post("", response_model=ReturnRead, status_code=201)
async def create_return(payload: ReturnCreate, session: SessionDep) -> ReturnRead:
    """Create a return for an existing order. D-09: only one Return per Order in v1."""
    order = (await session.execute(
        select(Order).where(Order.id == payload.order_id),
    )).scalar_one_or_none()
    if order is None:
        raise HTTPException(404, f"Order {payload.order_id} not found")
    existing = (await session.execute(
        select(Return).where(Return.order_id == payload.order_id),
    )).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(409, "Return already exists for this order")
    ret = Return(
        order_id=order.id,
        reason=payload.reason,
        status=ReturnStatus.OPENED,
        opened_at=datetime.now(UTC),
    )
    session.add(ret)
    await session.flush()
    return ReturnRead.model_validate(ret)


@router.get("/{return_id}", response_model=ReturnRead)
async def get_return(return_id: uuid.UUID, session: SessionDep) -> ReturnRead:
    """Get a single return by id."""
    ret = (await session.execute(
        select(Return).where(Return.id == return_id),
    )).scalar_one_or_none()
    if ret is None:
        raise HTTPException(404, f"Return {return_id} not found")
    return ReturnRead.model_validate(ret)
