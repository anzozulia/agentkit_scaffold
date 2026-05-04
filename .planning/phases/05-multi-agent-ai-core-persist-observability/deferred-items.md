# Phase 05 Deferred Items

Issues observed during execution that are out of scope (pre-existing or
unrelated to the plan changes). Tracked here for follow-up plans.

## Plan 05-08 (executed 2026-05-04)

### Pre-existing lint errors (out of scope)

`uv run ruff check .` reports 13 errors in files this plan did NOT touch.
None blocked the plan's success criteria; they were left untouched per
the `<scope_boundary>` rule.

| File | Issue |
|------|-------|
| `services/backend/alembic/versions/b7630a67cf01_initial_backend_schema.py` | E501/I001 (auto-generated migration; Phase 8 should add `extend-exclude = ["alembic/versions"]`) |
| `services/backend/alembic/versions/fe8a89f34ed5_add_chatkit_attachments_table.py` | E501/I001 (same) |
| `services/backend/app/agents/seed.py` | I001 import order |
| `services/backend/app/crm_tools/order.py` | I001 import order |
| `services/backend/app/settings.py` | I001 + E501 |
| `services/backend/tests/test_models_catalog.py:52` | B904 (raise-from in StopAsyncIteration) |

Recommend a Phase 8 lint sweep plan that auto-fixes these without scope creep
into Phase 5's logic.
