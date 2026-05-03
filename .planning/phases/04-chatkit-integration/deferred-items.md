# Phase 04 — Deferred Items

Items discovered during plan execution that are out of scope for the current
plan (per the SCOPE BOUNDARY rule) and routed forward.

## DEF-04-01: Pre-existing Ruff E501 in `tests/test_attachment_validation.py` (Wave-0 stub) — RESOLVED

- **Discovered:** Plan 04-05 final lint pass.
- **Issue:** `tests/test_attachment_validation.py` (created by plan 04-01 as a
  Wave-0 stub) has two long-comment lines (104 + 101 cols) that exceed the
  project's 100-col line-length limit. Ruff reports E501 on lines 10 + 12.
- **Why deferred:** Plan 04-05 modifies `app/chatkit/` and adds
  `tests/test_chatkit_context.py` + `tests/test_chatkit_store.py`. The
  attachment-validation stub file was authored by plan 04-01 and is replaced
  in plan 04-06 (AttachmentStoreImpl); fixing it here would be out of scope.
- **Routed to:** Plan 04-06 (Wave 2 sibling). When it rewrites the stub with
  the real test bodies, the long-comment lines disappear with the rewrite.
- **Resolution (Plan 04-06):** Stub fully rewritten by Task 2 — 8 real tests
  authored from scratch; no long-comment lines remain. `ruff check --no-cache
  tests/test_attachment_validation.py` -> All checks passed.
