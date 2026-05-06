"""Conversation — id is also the ChatKit thread_id (ARCHITECTURE 3.5).

Phase 4 PgChatKitStore writes the row at session creation. ``last_activity_at`` is
updated by PersistRunHooks (on_agent_end / on_tool_end / close_open_turn_with_error)
and PgChatKitStore.add_thread_item on every persisted activity (Bug A fix
260507-0hl). The Phase 7.2 ``ConversationRepo._persist_idle_status_if_needed``
helper reads (and lazily writes) ``ended_at`` on REST/WS detail paths once the
row has been idle for >60 min.

Phase 7.3 EXTENDS this model with two new fields (D-15 / D-16 LOCKED):

- ``customer_id``: Mapped[uuid.UUID], NOT NULL — the CRM customer this conversation
  binds to (set at session creation via the CRM lookup-or-create call). The Phase
  7.3 migration wipes existing demo conversations BEFORE adding this NOT NULL column.
- ``is_new_customer``: Mapped[bool], NOT NULL — denormalized snapshot of the CRM
  lookup ``created`` field; drives the admin 'New customer' badge (D-18). Captured
  once at session-creation time, never updated.

WR-03 — no FK on ``customer_id``: the dummy CRM lives in a SEPARATE Postgres
schema/database with its own ``Base`` and its own Alembic chain (see CLAUDE.md
"Dummy CRM lives in its own Postgres schema with its own Base and its own
Alembic"). A cross-database FK is impossible at the Postgres level, so
``customer_id`` here is a LOGICAL-ONLY reference — referential integrity is
NOT enforced by the database. Two consequences for forks:

1. If CRM data is ever wiped without a coordinated backend wipe, conversations
   point to phantom customers and admin lookups (``GET /api/customers/{id}``)
   surface 404. The Phase 7.3 migration's "wipe demo conversations" step is
   the v1 mitigation; commercial fork engagements should pair every CRM-side
   wipe with a backend-side ``DELETE FROM conversations`` (or a multi-step
   nullable -> backfill -> NOT NULL migration that re-resolves customer_ids
   against the live CRM).
2. Phase 8 deferred (one of two paths): either (a) move the CRM into the same
   Postgres schema and add a real FK, or (b) introduce a periodic
   reconciliation job that NULLs orphaned ``customer_id`` rows and pair the
   backend wipe with a CRM reseed flow.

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
    # Phase 7.3 D-15. WR-03: NO ForeignKey here — customers live in the CRM's
    # separate Postgres database, so this is a logical-only reference (no DB-
    # enforced referential integrity). See module docstring for the v1
    # mitigation + Phase 8 deferred reconciliation paths.
    customer_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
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
