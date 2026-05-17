"""add product_name to order_items

Revision ID: 06c2ab6377d7
Revises: be889354607d
Create Date: 2026-05-17 21:28:26.513991

quick-260517-tmj: snapshot Product.name onto OrderItem at place-time so the
agent (and admin UI) can render order positions in Ukrainian without joining
through products. Mirrors the D-02 customer_name denorm pattern.

Non-destructive 3-step migration (per CONTEXT.md D-2 + Phase 7.3 D-15 retrofit
shape) so existing rows survive: ADD COLUMN NULL -> UPDATE FROM products ->
ALTER NOT NULL.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision: str = '06c2ab6377d7'
down_revision: str | Sequence[str] | None = 'be889354607d'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # 1. Add column NULL so existing rows are accepted unchanged.
    op.add_column(
        "order_items",
        sa.Column("product_name", sa.String(length=255), nullable=True),
    )
    # 2. Backfill from products.name via UPDATE...FROM (Postgres-native).
    op.execute(
        """
        UPDATE order_items
        SET product_name = products.name
        FROM products
        WHERE order_items.product_id = products.id
        """,
    )
    # 3. Tighten to NOT NULL once every row is populated.
    op.alter_column("order_items", "product_name", nullable=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("order_items", "product_name")
