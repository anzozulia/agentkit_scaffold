"""phase06 indexes for admin REST query paths

Revision ID: 7702b94e6b6c
Revises: 4a82c1e5d09a
Create Date: 2026-05-04 18:10:26.782019

D-51 researcher recommendation: SHIP. Two indexes accelerate Phase 6 hot paths:

- ix_turns_conversation_id_started_at  — D-40 detail query: WHERE conversation_id = :id
                                          ORDER BY started_at ASC. Composite index lets
                                          Postgres skip the sort entirely (Index Only Scan).

- ix_turns_completed_at                — D-32 stats query: percentile_cont over
                                          WHERE completed_at >= :from AND completed_at < :to.
                                          Saves full table scan at fork-scale (10k+ turns).

Researcher analysis (RESEARCH.md §"Index Decision"): index size ~100KB total; INSERT cost +5%
on turns. Trade-off accepted because the seq-scan alternative makes Phase 7 dashboard tests
slow once Phase 8 ships the 50+ conversation seed.

Why ship now (not Phase 8): adding indexes after seed data is in place requires migration
+ re-seed. One migration now is cheaper than the Phase 8 retro-fit. Skipping the third
optional `tool_calls(completed_at)` index per researcher's call (existing ix_tool_calls_org_id_id
covers most query plans at v1 scale).
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op


# revision identifiers, used by Alembic.
revision: str = '7702b94e6b6c'
down_revision: str | Sequence[str] | None = '4a82c1e5d09a'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the two indexes on turns."""
    op.create_index(
        "ix_turns_conversation_id_started_at",
        "turns",
        ["conversation_id", "started_at"],
    )
    op.create_index(
        "ix_turns_completed_at",
        "turns",
        ["completed_at"],
    )


def downgrade() -> None:
    """Drop the two indexes (reverse order — safe even if a later migration depends)."""
    op.drop_index("ix_turns_completed_at", table_name="turns")
    op.drop_index("ix_turns_conversation_id_started_at", table_name="turns")
