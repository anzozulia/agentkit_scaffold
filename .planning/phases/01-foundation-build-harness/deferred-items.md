# Deferred Items — Phase 01 (foundation-build-harness)

Items discovered during execution that fall outside the current task's scope.

## Cross-Plan Issues (orchestrator-resolved post-merge)

### `httpx` not transitively bundled by `fastapi>=0.136,<0.137` (affects Plans 05 and 06)

**Discovered during:** Plan 01-06 Task 2 verification

**Issue:** `fastapi.testclient.TestClient` imports `starlette.testclient`, which requires `httpx` to be installed. Plan 05 (backend) and Plan 06 (CRM) both ship `test_health.py` using `TestClient` but the pyproject's dev deps list does NOT include `httpx`. As a result `pytest tests/` fails at collection time with:

```
RuntimeError: The starlette.testclient module requires the httpx package to be installed.
```

**Why deferred:**
- The plan acceptance criteria for Task 2 verify Python AST validity (`python3 -c "import ast; ast.parse(...)"`) — not test execution. AST validity passes.
- Plan 11 (build harness verification) is the gate that actually runs the tests.
- Both backend Plan 05 and CRM Plan 06 have the SAME issue — this is a cross-plan concern, not a CRM-specific bug.
- The plan explicitly requires test_health.py to be byte-identical between backend and CRM. Adding httpx to CRM's dev deps unilaterally would diverge from backend's pyproject and break that invariant.

**Recommended fix (Plan 11 or follow-up):** Add `httpx>=0.28` (or whichever pin matches Plan 11's environment) to BOTH `services/backend/pyproject.toml` and `services/crm/pyproject.toml` `[project.optional-dependencies].dev` blocks, then regenerate both `uv.lock`s. Keeps the byte-identical-test invariant; both services get the test runner working.

**Reference:** RESEARCH.md line 885 ("`TestClient` requires `httpx` transitively — FastAPI 0.136 bundles it via extras") — this assertion appears to be incorrect for fastapi 0.136 base install; httpx must be added explicitly.
