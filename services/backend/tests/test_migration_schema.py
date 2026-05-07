"""Pitfall #9 mitigation #2 + D-08 verification: alembic upgrade head against a
fresh DB succeeds and produces exactly 8 tables (Phase 3 baseline 7 + Phase 4 D-06).

This test is the LIVE verification of the assertion `len(target_metadata.tables) > 0`
that Plan 04's alembic/env.py contains. The env.py assertion fires at autogenerate
time; this test fires at test time, with a stricter == 8 (Phase 3 D-08 + Phase 4
D-06: chatkit_attachments).

Strategy: import the metadata via the production code path (mirrors what alembic/env.py
does), assert table count + table names. We do NOT actually run `alembic upgrade head`
inside this test — the conftest fixture already runs Base.metadata.create_all on a
fresh DB; this test just verifies the metadata object reflects the expected schema.
The "real" alembic upgrade is exercised by `make migrate-backend` in Plan 04 + the
SC1 verification gate in Plan 08.

Phase 7.3 EXTENDS this test file with column + index assertions for the
``customer_id`` + ``is_new_customer`` + composite ``(org_id, customer_id)`` index
additions to ``conversations`` (D-15 / D-16 / ADR 0001), plus a static check on
the migration body for the LOCKED FK-respecting wipe order.
"""
from __future__ import annotations

import pathlib

import app.persistence.models  # noqa: F401  — side-effect: registers all 8 models
from app.persistence.base import Base


def test_target_metadata_has_exactly_nine_tables() -> None:
    """Phase 3 D-08 + Phase 4 D-06 + Phase 7.4 D-12: the 9 backend tables —
    admin_users, agent_configs, conversations, turns, tool_calls,
    chatkit_threads, chatkit_items, chatkit_attachments, run_items.

    Plan 04's alembic/env.py asserts len(target_metadata.tables) > 0; this test
    pins the exact count to defend against regressions where a model is added
    or removed without coordination.
    """
    table_names = sorted(Base.metadata.tables.keys())
    assert len(table_names) == 9, (
        f"D-06/D-08/D-12 violation: expected 9 backend tables, got {len(table_names)}: "
        f"{table_names}"
    )
    expected = sorted([
        "admin_users",
        "agent_configs",
        "conversations",
        "turns",
        "tool_calls",
        "chatkit_threads",
        "chatkit_items",
        "chatkit_attachments",
        "run_items",
    ])
    assert table_names == expected, (
        f"Unexpected table set:\n  expected: {expected}\n  got: {table_names}"
    )


def test_each_table_has_org_id_column() -> None:
    """ADR 0001: every persisted model carries an org_id column."""
    for table_name, table in Base.metadata.tables.items():
        column_names = {c.name for c in table.columns}
        assert "org_id" in column_names, (
            f"ADR 0001 violation: table '{table_name}' missing org_id column. "
            f"columns: {sorted(column_names)}"
        )


def test_each_table_has_composite_org_id_id_index() -> None:
    """ADR 0001: every table has a composite (org_id, id) index named ix_<table>_org_id_id."""
    for table_name, table in Base.metadata.tables.items():
        expected_index_name = f"ix_{table_name}_org_id_id"
        # `idx.name` is typed `quoted_name | None`; coerce to str for the in-check
        # and the sorted-for-error-message path.
        index_names = {str(idx.name) for idx in table.indexes if idx.name is not None}
        assert expected_index_name in index_names, (
            f"ADR 0001 violation: table '{table_name}' missing composite index "
            f"'{expected_index_name}'. found: {sorted(index_names)}"
        )


# ---------------------------------------------------------------------------
# Phase 7.3 additions — D-15 / D-16 / ADR 0001 verification.
# ---------------------------------------------------------------------------


def test_phase_7_3_customer_id_column_exists_and_not_null() -> None:
    """ROADMAP-7.3-12 + D-15: customer_id column exists, NOT NULL, type uuid.

    Note: SQLAlchemy ``Uuid()`` renders as ``CHAR(32)`` under the dialect-agnostic
    ``str(col.type)`` form (since SQLAlchemy 2.0 emits ``CHAR(32)`` for non-Postgres
    backends). We assert on ``type(col.type).__name__`` instead to capture the
    declared column type ("Uuid"), independent of dialect rendering.
    """
    table = Base.metadata.tables["conversations"]
    cols = {c.name: c for c in table.columns}
    assert "customer_id" in cols, f"customer_id missing; got {sorted(cols)}"
    col = cols["customer_id"]
    assert col.nullable is False, "customer_id must be NOT NULL (D-15 LOCKED)"
    assert type(col.type).__name__ == "Uuid", (
        f"customer_id must be Uuid-typed; got {type(col.type).__name__} ({col.type})"
    )


def test_phase_7_3_is_new_customer_column_exists_and_not_null() -> None:
    """D-16: is_new_customer column exists, NOT NULL, type boolean."""
    table = Base.metadata.tables["conversations"]
    cols = {c.name: c for c in table.columns}
    assert "is_new_customer" in cols, f"is_new_customer missing; got {sorted(cols)}"
    col = cols["is_new_customer"]
    assert col.nullable is False, "is_new_customer must be NOT NULL (D-16 LOCKED)"
    assert type(col.type).__name__ == "Boolean", (
        f"is_new_customer must be Boolean-typed; got {type(col.type).__name__} ({col.type})"
    )


def test_phase_7_3_composite_index_exists() -> None:
    """ADR 0001 composite (org_id, customer_id) index exists with correct column order."""
    table = Base.metadata.tables["conversations"]
    target = next(
        (i for i in table.indexes
         if str(i.name) == "ix_conversations_org_id_customer_id"),
        None,
    )
    assert target is not None, (
        "composite index missing; got "
        f"{sorted(str(i.name) for i in table.indexes if i.name)}"
    )
    column_names = [c.name for c in target.columns]
    assert column_names == ["org_id", "customer_id"], (
        f"index column order matters per ADR 0001; got {column_names}"
    )


def test_phase_7_3_data_wipe_order() -> None:
    """D-15 LOCKED FK delete order — read the migration file and assert the
    DELETE statements appear in the canonical FK child→parent sequence.

    Plan-spec drift guard: do not hard-code the migration text here; read it.
    """
    versions_dir = pathlib.Path(__file__).resolve().parents[1] / "alembic" / "versions"
    candidates = list(versions_dir.glob("*phase7_3_customer_id*.py"))
    assert len(candidates) == 1, (
        f"expected exactly one phase7.3 migration; got {candidates}"
    )
    text = candidates[0].read_text()
    # Search for the executable `op.execute("DELETE FROM ...")` form so the
    # docstring's narrative reference to `DELETE FROM conversations` (which
    # appears BEFORE the actual statements) doesn't pollute index lookups.
    expected_order = [
        'op.execute("DELETE FROM tool_calls")',
        'op.execute("DELETE FROM turns")',
        'op.execute("DELETE FROM chatkit_attachments")',
        'op.execute("DELETE FROM chatkit_items")',
        'op.execute("DELETE FROM chatkit_threads")',
        'op.execute("DELETE FROM conversations")',
    ]
    indices = [text.find(needle) for needle in expected_order]
    for needle, idx in zip(expected_order, indices, strict=True):
        assert idx >= 0, f"missing: {needle}"
    assert indices == sorted(indices), (
        f"FK delete order violates D-15: {list(zip(expected_order, indices, strict=True))}"
    )


# ---------------------------------------------------------------------------
# Phase 7.4 additions — D-12 RunItem model verification.
# ---------------------------------------------------------------------------


def test_phase_7_4_run_items_columns() -> None:
    """D-12 LOCKED: run_items has the exact 8 columns specified in CONTEXT.

    Asserts each column by name and the type class (dialect-agnostic per the
    Phase 7.3 customer_id pattern at lines 88-91). All 8 columns are NOT NULL
    because every replay-store row needs a complete payload.
    """
    table = Base.metadata.tables["run_items"]
    cols = {c.name: c for c in table.columns}
    expected_names = {
        "id", "org_id", "conversation_id", "run_id",
        "seq", "item_type", "item_payload", "created_at",
    }
    assert set(cols) == expected_names, (
        f"D-12 violation: run_items column names mismatch.\n"
        f"  expected: {sorted(expected_names)}\n  got: {sorted(cols)}"
    )
    # Type checks per D-12.
    assert type(cols["id"].type).__name__ == "Uuid"
    assert type(cols["org_id"].type).__name__ == "Uuid"
    assert type(cols["conversation_id"].type).__name__ == "Uuid"
    assert type(cols["run_id"].type).__name__ == "Uuid"
    assert type(cols["seq"].type).__name__ == "Integer"
    assert type(cols["item_type"].type).__name__ == "Text"
    assert type(cols["item_payload"].type).__name__ == "JSONB"
    assert type(cols["created_at"].type).__name__ == "DateTime"
    # Nullability — every column required.
    for cname, col in cols.items():
        assert col.nullable is False, (
            f"D-12 violation: run_items.{cname} must be NOT NULL"
        )


def test_phase_7_4_run_items_composite_index() -> None:
    """D-12 LOCKED: run_items has the (org_id, conversation_id, seq) composite
    index for the replay-load access pattern.

    SELECT * FROM run_items WHERE org_id=:o AND conversation_id=:c
      ORDER BY (run_id, seq)
    uses this index for index-only scan + ORDER BY without a sort. ADR 0001
    org_id-first ordering keeps the index fork-safe for multi-tenant deployments.
    """
    table = Base.metadata.tables["run_items"]
    index_by_name = {
        str(idx.name): idx for idx in table.indexes if idx.name is not None
    }
    assert "ix_run_items_org_conv_seq" in index_by_name, (
        f"D-12 violation: ix_run_items_org_conv_seq missing. "
        f"present indexes: {sorted(index_by_name)}"
    )
    idx = index_by_name["ix_run_items_org_conv_seq"]
    col_names = [str(c.name) for c in idx.columns]
    assert col_names == ["org_id", "conversation_id", "seq"], (
        f"D-12 violation: index columns must be in order "
        f"['org_id', 'conversation_id', 'seq']; got {col_names}"
    )
