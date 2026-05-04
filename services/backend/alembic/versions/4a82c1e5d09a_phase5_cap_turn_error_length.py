"""phase5 cap turn error length (WR-09)

Revision ID: 4a82c1e5d09a
Revises: 3f40089ebf64
Create Date: 2026-05-04 16:00:00.000000

WR-09: cap turns.error at VARCHAR(64) — matching agent_name's 64-char cap.
Phase 5 always stores ``type(exc).__name__`` (small); pinning the schema
makes the "no traceback / no str(exc)" intent self-enforcing. A future
commit that tried to write a multi-MB traceback would fail at the DB layer
rather than silently bloating the admin REST response.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision: str = "4a82c1e5d09a"
down_revision: str | Sequence[str] | None = "3f40089ebf64"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Convert turns.error from TEXT to VARCHAR(64).

    Existing rows in v1 only ever hold ``type(exc).__name__`` (well under 64
    chars), so the conversion is a metadata-only change for the data already
    in the column. The cast is added defensively in case any future fork
    migrates from a wider column.
    """
    op.alter_column(
        "turns",
        "error",
        type_=sa.String(64),
        existing_type=sa.Text(),
        existing_nullable=True,
        postgresql_using="error::varchar(64)",
    )


def downgrade() -> None:
    """Revert turns.error back to TEXT."""
    op.alter_column(
        "turns",
        "error",
        type_=sa.Text(),
        existing_type=sa.String(64),
        existing_nullable=True,
    )
