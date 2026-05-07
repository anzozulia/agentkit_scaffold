"""phase7.4 run_items replay store

Revision ID: 9c7d2f3a4e10
Revises: a427eb3aa96c
Create Date: 2026-05-07 12:00:00.000000

D-12 LOCKED: NEW table; no data wipe (no analogous FK/NOT-NULL retrofit on
existing rows). Existing conversations carry on with empty replay history,
which is correct under the new code path (they replay nothing on the next
message until they generate new run-items).

Schema rationale per CONTEXT D-12:
- (id UUID PK, org_id UUID, conversation_id UUID FK, run_id UUID,
   seq INTEGER, item_type TEXT, item_payload JSONB, created_at TIMESTAMPTZ)
- Index (org_id, conversation_id, seq) for replay-load access pattern.
- Index (org_id, id) per ADR 0001 composite invariant.
- org_id per ADR 0001 fork-safety.
- run_id groups items from a single Runner.run_streamed invocation
  (forensics + per-run debugging).
- seq is 0-indexed integer per (conversation_id, run_id) preserving emit-order
  (AI-SPEC §3 Pitfall #7 — sort by timestamp alone is non-deterministic).
- item_payload stores raw model_dump(mode='json') of the RunItem; the
  to_input_item() projection happens at LOAD time (D-12 schema choice —
  preserves forensic fidelity).

ROADMAP-7.4-5: migration is non-destructive for the v1 demo seed. Existing
conversations re-apply cleanly; demo seed needs no changes (no new seed
rows for run_items — they're written at runtime by RunItemRepo.bulk_insert).
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "9c7d2f3a4e10"
down_revision: str | Sequence[str] | None = "a427eb3aa96c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the run_items table + composite indexes. NEW table, no data wipe."""
    op.create_table(
        "run_items",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column(
            "conversation_id",
            sa.Uuid(),
            sa.ForeignKey("conversations.id"),
            nullable=False,
        ),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("item_type", sa.Text(), nullable=False),
        sa.Column(
            "item_payload",
            sa.dialects.postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    # ADR 0001: every table carries an ix_<table>_org_id_id composite for the
    # admin-side filter shape. Single-tenant degenerates to a constant; fork-safe.
    op.create_index(
        "ix_run_items_org_id_id",
        "run_items",
        ["org_id", "id"],
    )
    # D-12 replay-load access pattern:
    # SELECT * FROM run_items WHERE org_id=:o AND conversation_id=:c
    #   ORDER BY (run_id, seq).
    op.create_index(
        "ix_run_items_org_conv_seq",
        "run_items",
        ["org_id", "conversation_id", "seq"],
    )
    # The single-column org_id index from the model definition (index=True on the
    # Mapped column) is implicit in SQLAlchemy's create_all path; under Alembic
    # we declare it explicitly so the migration generates the same DDL as a
    # fresh Base.metadata.create_all would.
    # W6 fix: use op.f("ix_run_items_org_id") to match SQLAlchemy's auto-naming
    # convention for column-level index=True. Without op.f(), the migration's
    # bare-named index can drift from metadata's auto-named index, causing
    # Alembic schema-diff tools to flag "extra index in DB but not in metadata".
    # Mirrors the Phase 7.3 chatkit_attachments migration's op.f() pattern.
    op.create_index(
        op.f("ix_run_items_org_id"),
        "run_items",
        ["org_id"],
    )


def downgrade() -> None:
    """Drop indexes then table."""
    # W6 fix: drop_index also uses op.f() for the column-level org_id index to
    # match the upgrade's auto-named index. The two composite indexes use bare
    # names (matching their __table_args__ Index() declarations).
    op.drop_index(op.f("ix_run_items_org_id"), table_name="run_items")
    op.drop_index("ix_run_items_org_conv_seq", table_name="run_items")
    op.drop_index("ix_run_items_org_id_id", table_name="run_items")
    op.drop_table("run_items")
