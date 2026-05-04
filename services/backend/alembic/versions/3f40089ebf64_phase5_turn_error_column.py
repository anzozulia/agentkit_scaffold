"""phase5 turn error column

Revision ID: 3f40089ebf64
Revises: 6e31ce6ff11f
Create Date: 2026-05-04 10:50:37.000000

Phase 5 D-08 + D-10 require a sentinel-free error tag on the Turn row:
- max_turns_exceeded -> caught in respond() try/except, hooks write Turn.error
- crash/cancel -> hooks.close_open_turn_with_error writes Turn.error

NULL means "no error" (the success path). NOT NULL would force a sentinel like
"none" / "ok" -- fragile; NULL is the canonical "no value" in SQL.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision: str = "3f40089ebf64"
down_revision: str | Sequence[str] | None = "6e31ce6ff11f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add nullable error TEXT column to turns."""
    op.add_column(
        "turns",
        sa.Column("error", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    """Remove the error column."""
    op.drop_column("turns", "error")
