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
"""
from __future__ import annotations

import app.persistence.models  # noqa: F401  — side-effect: registers all 8 models
from app.persistence.base import Base


def test_target_metadata_has_exactly_eight_tables() -> None:
    """Phase 3 D-08 + Phase 4 D-06: the 8 backend tables — admin_users, agent_configs,
    conversations, turns, tool_calls, chatkit_threads, chatkit_items, chatkit_attachments.

    Plan 04's alembic/env.py asserts len(target_metadata.tables) > 0; this test
    pins the exact count to defend against regressions where a model is added
    or removed without coordination.
    """
    table_names = sorted(Base.metadata.tables.keys())
    assert len(table_names) == 8, (
        f"D-06/D-08 violation: expected 8 backend tables, got {len(table_names)}: "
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
