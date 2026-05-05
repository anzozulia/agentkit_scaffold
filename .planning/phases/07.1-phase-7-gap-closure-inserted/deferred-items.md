# Phase 7.1 — Deferred Items

Items discovered during plan execution that are out of scope for the current plan.

## From Plan 07.1-01 (FRONTEND_ORIGINS NoDecode fix)

### Pre-existing test failure: `test_production_with_all_rotated_succeeds_phase_4`

**Where:** `services/backend/tests/test_settings_chatkit.py:105`

**Symptom:** Asserts `s.frontend_origins == ["http://localhost:5173"]` but receives the
4-element list (`["http://localhost:5173","http://localhost:5174","http://127.0.0.1:5173","http://127.0.0.1:5174"]`)
that the UAT hot-fix wrote into the running container's `.env` for the
FRONTEND_ORIGINS variable.

**Root cause:** The test calls `_build_settings()` which uses `Settings(_env_file=None, ...)`,
but pydantic-settings still reads `os.environ` (per Phase 4 Plan 02 learning). The
container's `.env`-derived FRONTEND_ORIGINS env var leaks into the test, overriding
the declared default.

**Why pre-existing:** The failure existed on master HEAD before this plan's changes;
verified by running `docker compose exec -T backend uv run pytest tests/test_settings_chatkit.py::test_production_with_all_rotated_succeeds_phase_4`
on the baseline commit (no Plan 07.1-01 changes). Result: same 1 failed.

**Why deferred:** Out of scope per SCOPE BOUNDARY (issue not caused by this task's
changes). The fix is one line — add `monkeypatch.delenv("FRONTEND_ORIGINS", raising=False)`
to the test, mirroring the pattern already used in `test_crm_base_url_is_required`
(test_settings.py:151) and the new Plan 07.1-01 tests. Should be picked up by a
follow-up "test hygiene" plan or rolled into the phase verification pass.

**Impact:** 1 failure in the full backend suite (269 passed, 1 failed, 1 skipped).
Does not block Plan 07.1-01 acceptance criteria — all 3 new tests pass and the
remaining settings tests are green.
