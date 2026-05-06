"""phase7.3 customer_id on conversations + is_new_customer + data wipe

Revision ID: a427eb3aa96c
Revises: 7702b94e6b6c
Create Date: 2026-05-06 17:28:30.000000

D-15 LOCKED: single-step migration; wipes existing demo conversations (dev/UAT/seed
data, not real users — Phase 8 reseed restores demo data with customer_id populated).
D-16 LOCKED: is_new_customer NOT NULL column added at the same time.
ADR 0001: composite (org_id, customer_id) index for fork-safety.

FK delete order (verified against existing migrations + RESEARCH §Pattern 4):
    tool_calls -> turns -> chatkit_attachments -> chatkit_items -> chatkit_threads -> conversations

NOTE: chatkit_attachments has ON DELETE CASCADE on conversation_id (migration
6e31ce6ff11f), so theoretically `DELETE FROM conversations` would cascade-delete
attachments. Explicit deletion is kept for safety AND because D-15 LOCKED the order.

The downgrade reverses the schema additions; the data wipe is one-way (acceptable
per D-15 — this migration runs in dev/UAT only in v1; production fork engagements
take a multi-step nullable -> backfill -> NOT NULL path instead).
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'a427eb3aa96c'
down_revision: str | Sequence[str] | None = '7702b94e6b6c'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Wipe existing demo conversations + dependent rows (D-15 LOCKED order).
    op.execute("DELETE FROM tool_calls")
    op.execute("DELETE FROM turns")
    op.execute("DELETE FROM chatkit_attachments")
    op.execute("DELETE FROM chatkit_items")
    op.execute("DELETE FROM chatkit_threads")
    op.execute("DELETE FROM conversations")

    # 2. Add columns NOT NULL (table is now empty — safe to add NOT NULL without
    #    server_default per RESEARCH §"Pitfall 4").
    op.add_column(
        "conversations",
        sa.Column("customer_id", sa.Uuid(), nullable=False),
    )
    op.add_column(
        "conversations",
        sa.Column("is_new_customer", sa.Boolean(), nullable=False),
    )

    # 3. Composite (org_id, customer_id) index — ADR 0001 fork-safety.
    op.create_index(
        "ix_conversations_org_id_customer_id",
        "conversations",
        ["org_id", "customer_id"],
    )


def downgrade() -> None:
    """Reverse schema additions. Data wipe is one-way (acceptable per D-15)."""
    op.drop_index(
        "ix_conversations_org_id_customer_id",
        table_name="conversations",
    )
    op.drop_column("conversations", "is_new_customer")
    op.drop_column("conversations", "customer_id")
