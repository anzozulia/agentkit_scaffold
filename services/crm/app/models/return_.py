"""Return model with ReturnStatus enum.

Filename has trailing underscore to avoid the Python `return` keyword.
Class is `Return` (no underscore).

D-09: per-order returns in v1 (UNIQUE constraint on order_id).
"""
from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import SINGLE_TENANT_ORG_ID, Base


class ReturnStatus(str, enum.Enum):  # noqa: UP042  # plan must_haves: native ENUM emission
    OPENED = "opened"
    APPROVED = "approved"
    REJECTED = "rejected"
    RESOLVED = "resolved"


class Return(Base):
    __tablename__ = "returns"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False, default=SINGLE_TENANT_ORG_ID, index=True,
    )
    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("orders.id"), nullable=False, unique=True,  # D-09: one Return per Order
    )
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[ReturnStatus] = mapped_column(nullable=False, default=ReturnStatus.OPENED)
    opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
    )

    __table_args__ = (
        Index("ix_returns_org_id_id", "org_id", "id"),
    )
