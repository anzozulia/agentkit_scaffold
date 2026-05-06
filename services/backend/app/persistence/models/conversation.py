"""Conversation — id is also the ChatKit thread_id (ARCHITECTURE 3.5).

Phase 4 PgChatKitStore writes; Phase 5 PersistRunHooks updates last_activity_at.

Phase 7.3 EXTENDS this model with two new fields (D-15 / D-16 LOCKED):

- ``customer_id``: Mapped[uuid.UUID], NOT NULL — the CRM customer this conversation
  binds to (set at session creation via the CRM lookup-or-create call). The Phase
  7.3 migration wipes existing demo conversations BEFORE adding this NOT NULL column.
- ``is_new_customer``: Mapped[bool], NOT NULL — denormalized snapshot of the CRM
  lookup ``created`` field; drives the admin 'New customer' badge (D-18). Captured
  once at session-creation time, never updated.

ADR 0001: the composite ``(org_id, customer_id)`` index is REQUIRED — single-tenant
in v1 but the multi-tenant fork story depends on the index already being composite.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.persistence.base import SINGLE_TENANT_ORG_ID, Base


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False, default=SINGLE_TENANT_ORG_ID, index=True,
    )
    user_name: Mapped[str] = mapped_column(String(255), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(nullable=False)  # Phase 7.3 D-15
    is_new_customer: Mapped[bool] = mapped_column(nullable=False)   # Phase 7.3 D-16
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False,
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False,
    )
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)

    __table_args__ = (
        Index("ix_conversations_org_id_id", "org_id", "id"),
        Index("ix_conversations_org_id_customer_id", "org_id", "customer_id"),  # Phase 7.3 ADR 0001
    )
