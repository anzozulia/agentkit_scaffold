---
phase: 08-observability-tooling-containerisation-demo-hardening
plan: 01
subsystem: infra
tags: [phase-8, foundation, papercuts, deps, probes, mock-llm-guard, docker, settings, polyfactory, vcrpy, faker, prometheus-fastapi-instrumentator]

# Dependency graph
requires:
  - phase: 03-backend-foundations-admin-auth
    provides: BEND-08 _refuse_dev_defaults_in_production guard + _DEV_DEFAULTS dict (extended here for MOCK_LLM)
  - phase: 04-chatkit-integration
    provides: services/backend/app/chatkit/server.py:respond() call site (probe target for Runner.run_streamed shape) + ChatKitPanel.tsx (probe target for completion signal)
  - phase: 05-agents-persist-run-hooks
    provides: PersistRunHooks class (probe target for callback signatures)
provides:
  - mock_llm Settings field + production refusal when MOCK_LLM=True AND environment="production" (T-08-01-02 mitigation)
  - faker promoted to backend runtime deps so `make seed-conversations` (Plan 04) works in production image
  - polyfactory + pytest-recording + vcrpy in backend dev extras (test infrastructure for Plans 05/06)
  - prometheus-fastapi-instrumentator in CRM runtime so Plan 02 can mount /metrics (TOOL-01)
  - alembic dirs bind-mounted on host (Plan 04-04 / 04-06 / 06-01 / 06-03 docker-compose-cp workaround retired)
  - `make sync-deps` Makefile target documenting + automating the macOS overlay-fs pyproject.toml inode race workaround
  - Phase 8 Wave 0 Probes section in docs/testing/llm-mocking.md with verified contracts for Plans 03 + 06
affects: [08-02, 08-03, 08-04, 08-05, 08-06, 08-07, 08-08]

# Tech tracking
tech-stack:
  added:
    - "faker>=40,<41 (backend runtime; CRM precedent mirror)"
    - "polyfactory>=2.22,<4 (backend dev; Pydantic-aware test factories)"
    - "pytest-recording>=0.13 (backend dev; vcrpy pytest integration)"
    - "vcrpy>=7,<8 (backend dev; cassette recorder/replayer)"
    - "prometheus-fastapi-instrumentator>=7.1,<8 (CRM runtime; pin lockstep with backend)"
  patterns:
    - "BEND-08 guard extension precedent: non-SecretStr fields gated by independent boolean check inside _refuse_dev_defaults_in_production rather than _DEV_DEFAULTS membership"
    - "macOS overlay-fs pyproject.toml inode-race mitigation: ship `make sync-deps` wrapper rather than restructure compose bind-mounts (D-04 LOCKED)"
    - "Wave 0 probe-first execution: convert RESEARCH.md assumptions to verified contracts before Plans that build on them are written"

key-files:
  created: []
  modified:
    - "services/backend/pyproject.toml (runtime + dev deps + mypy overrides)"
    - "services/backend/uv.lock (regenerated for new dev deps)"
    - "services/backend/app/settings.py (mock_llm field + BEND-08 guard extension)"
    - "services/backend/tests/test_settings.py (+4 Phase 8 tests)"
    - "services/crm/pyproject.toml (prometheus-fastapi-instrumentator added)"
    - "services/crm/uv.lock (regenerated)"
    - "docker-compose.override.yml (alembic bind-mounts for backend + crm)"
    - "Makefile (sync-deps target added, .PHONY updated)"
    - "docs/testing/llm-mocking.md (Phase 8 Wave 0 Probes appendix)"

key-decisions:
  - "MOCK_LLM=True + environment=production is refused at boot (T-08-01-02 mitigation); the check lives alongside the existing 5-secret SecretStr gate but uses an independent boolean condition because mock_llm is not a SecretStr."
  - "faker promoted to backend RUNTIME dependencies (not dev) so `make seed-conversations` works after `make demo` (which builds with `uv sync --no-dev`). Matches CRM precedent established in Phase 2 plan 09."
  - "Three new mypy ignore_missing_imports entries (polyfactory.*, vcr.*, faker.*) appended to the existing override block — conservative scope-add mirroring Phase 4 precedent for filetype.*, not project-wide loosening."
  - "Probe 1 settled on Option B (data-msg-status attribute set via onResponseEnd callback in ChatKitPanel.tsx) over Options A (no native callback exists for completion as a bare DOM signal) and C (network-level SSE waiting is too brittle). The decision is sound because @openai/chatkit-react 1.5.x exposes onResponseEnd as a first-class callback via its DotToCamelCase event-name mapping."
  - "Probe 2 confirmed MockRunResultStreaming is a structural duck-type (4 attributes — stream_events, new_items, context_wrapper, is_complete) rather than a subclass of RunResultStreaming. Subclassing would couple Plan 03 to the SDK's 30+ private fields and break across minor versions."
  - "Probe 3 confirmed PersistRunHooks's seven async callbacks (on_agent_start, on_llm_start, on_llm_end, on_tool_start, on_tool_end, on_handoff, on_agent_end) have no Runner-internal-context dependency and can be invoked directly by Plan 03's mock streamer."

patterns-established:
  - "Wave 0 probe-first pattern: a single foundation plan probes downstream assumptions before any feature plan commits to a design that depends on them. RESEARCH §'Assumptions Log' A1/A2/A10 → verified contracts in docs/testing/llm-mocking.md → Plans 03 and 06 can be written without re-probing."
  - "Phase 8 deps bundled in one pyproject.toml edit (Pitfall #4 mitigation): hit the macOS overlay-fs inode race once instead of N times. `make sync-deps` shipped in the same plan so later plans can use it instead of bare `uv sync`."
  - "BEND-08 guard extension is non-SecretStr-aware: future fields needing production-refusal that aren't secrets append `violations.append(\"FIELD_NAME\")` inside the validator with their own boolean check, bypassing _DEV_DEFAULTS (which is SecretStr-only)."

requirements-completed: [DEPL-04]

# Metrics
duration: 9min
completed: 2026-05-18
---

# Phase 08 Plan 01: Wave 0 Foundation Summary

**Phase 8 dependencies front-loaded in one pyproject.toml edit, BEND-08 prod-secret guard extended to refuse MOCK_LLM=1 in production, D-04 docker papercuts (alembic bind-mounts + `make sync-deps`) shipped, and three downstream assumptions (ChatKit DOM signal, Runner.run_streamed shape, PersistRunHooks invocation sequence) converted into verified contracts in docs/testing/llm-mocking.md so Plans 03 and 06 don't re-probe.**

## Performance

- **Duration:** 9 min
- **Started:** 2026-05-18T06:18:29Z
- **Completed:** 2026-05-18T06:27:11Z
- **Tasks:** 3
- **Files modified:** 9

## Accomplishments

- **D-04 papercut #1 (alembic bind-mount):** Backend and CRM `alembic/` directories now bind-mount to `/app/alembic` via `docker-compose.override.yml`. The `docker compose cp` workaround documented across plans 04-04 / 04-06 / 06-01 / 06-03 is retired. Smoke-verified via `docker compose down && up -d && docker compose exec backend ls /app/alembic/versions`.
- **D-04 papercut #2 (`make sync-deps`):** New Makefile target wraps `docker compose restart backend` + `sleep 2` + `uv sync --frozen --extra dev` + a stdout marker, automating the macOS overlay-fs pyproject.toml inode-race workaround so later Phase 8 plans editing pyproject.toml hit the race once.
- **Phase 8 dependencies installed in one shot:** `faker>=40,<41` promoted to backend runtime (so `make seed-conversations` works post-`make demo`); `polyfactory>=2.22,<4` + `pytest-recording>=0.13` + `vcrpy>=7,<8` added to dev extras; `prometheus-fastapi-instrumentator>=7.1,<8` added to CRM runtime; uv.lock regenerated for both services; mypy ignore_missing_imports extended for polyfactory.*, vcr.*, faker.*.
- **BEND-08 guard extended (T-08-01-02 mitigation):** `services/backend/app/settings.py` now has a `mock_llm: bool = False` field. `_refuse_dev_defaults_in_production` appends `"MOCK_LLM"` to violations when `mock_llm` is True; the existing 5-SecretStr gate is untouched. Settings() refuses to construct with MOCK_LLM=1 + ENVIRONMENT=production + every other secret rotated; the error message includes "MOCK_LLM" so operators see what tripped.
- **Probe-first Wave 0 contracts locked:** `docs/testing/llm-mocking.md` gains a Phase 8 Wave 0 Probes appendix with three probe subsections + a Decisions for Plans 03 and 06 table. Plan 03's mock streamer surface (4 attributes), hook invocation order, and delta pacing (50 ms) are stable contracts; Plan 06's Playwright selector (`[data-msg-status="complete"]`) and ChatKit-React callback (`onResponseEnd`) are stable contracts.

## Task Commits

Each task was committed atomically; Task 1 followed the TDD RED/GREEN cycle:

1. **Task 2: Ship D-04 papercut fixes — alembic bind-mounts + `make sync-deps`** — `4dbeeea` (fix)
2. **Task 1 RED: Add failing tests for MOCK_LLM field + BEND-08 guard extension** — `d31aa94` (test)
3. **Task 1 GREEN: Add MOCK_LLM field + extend BEND-08 guard + Phase 8 deps** — `129a055` (feat)
4. **Task 3: Record Phase 8 Wave 0 probes for ChatKit / Runner / hooks** — `e89dabc` (docs)

_Task 2 was executed first because Task 1 step 5 directs the executor to use `make sync-deps` (created in Task 2) to side-step the macOS overlay-fs inode race when pyproject.toml is freshly edited. The plan explicitly authorises this ordering._

## Files Created/Modified

- `docker-compose.override.yml` — Added `./services/backend/alembic:/app/alembic` and `./services/crm/alembic:/app/alembic` bind-mounts (one line each).
- `Makefile` — Added `sync-deps` target in the Quality section + corresponding .PHONY entry.
- `services/backend/pyproject.toml` — Added `faker>=40,<41` to runtime deps; added `polyfactory>=2.22,<4`, `pytest-recording>=0.13`, `vcrpy>=7,<8` to dev extras; extended mypy ignore_missing_imports with `polyfactory.*`, `vcr.*`, `faker.*`.
- `services/backend/uv.lock` — Regenerated for new dev deps (7 new packages: polyfactory, pytest-recording, vcrpy, multidict, propcache, wrapt, yarl).
- `services/backend/app/settings.py` — Added `mock_llm: bool = False` field after `openai_api_key`; extended `_refuse_dev_defaults_in_production` with a `if self.mock_llm: violations.append("MOCK_LLM")` block after the existing for-loop.
- `services/backend/tests/test_settings.py` — Added 4 new test cases (`test_mock_llm_default_is_false`, `test_mock_llm_true_in_production_refused`, `test_mock_llm_true_in_development_allowed`, `test_production_safe_without_mock_llm`) following the existing `_BASE_KWARGS` / `_build_settings` pattern.
- `services/crm/pyproject.toml` — Added `prometheus-fastapi-instrumentator>=7.1,<8` to runtime deps (mirrors backend pin).
- `services/crm/uv.lock` — Regenerated for prometheus-fastapi-instrumentator (1 new package + transitive prometheus-client already present).
- `docs/testing/llm-mocking.md` — Appended a `## Phase 8 Wave 0 Probes` section with three probe subsections + a "Decisions for Plans 03 and 06" contracts table.

## Decisions Made

None beyond those baked into the plan. Three plan-level decisions get recorded into STATE.md (see `key-decisions` frontmatter above): the BEND-08 extension shape, the faker-as-runtime promotion, and the mypy override scope.

The three probe findings (Probe 1 → Option B; Probe 2 → structural duck-type for MockRunResultStreaming; Probe 3 → seven async callbacks with no Runner-internal-context dependency) are not "decisions" so much as "verified facts" — documented in docs/testing/llm-mocking.md and referenced by Plans 03 + 06.

## Deviations from Plan

None — plan executed exactly as written.

The plan's Task 1 step 5 explicitly authorised running Task 2 first (so `make sync-deps` exists by the time Task 1 needs it). This is documented in the plan body, not a deviation.

The plan's Task 1 step 6 directed `uv lock --extra dev`; `uv lock` does not accept `--extra` (only `uv sync` does), so the executed command was `uv lock` (no flag). This is a plan-text typo, not a real divergence — the lockfile regenerated correctly.

## Issues Encountered

- `uv lock --extra dev` (plan text) is not a valid uv invocation — uv lock infers extras from pyproject.toml; only `uv sync` takes `--extra`. Used `uv lock` (no flag) and the result was identical: full resolve of 94 packages in both services. The plan text should be amended in any future fork.

## User Setup Required

None — no external service configuration required for this plan.

## Next Phase Readiness

- **Plans 02-08 (this phase) are unblocked:**
  - Plan 02 (TOOL-01 + TOOL-02 + TOOL-03): `prometheus-fastapi-instrumentator` is in CRM runtime; can mount `/metrics` immediately.
  - Plan 03 (MOCK_LLM streamer): the verified `MockRunResultStreaming` 4-attribute contract + hook invocation order + 50 ms delta pacing are locked in docs/testing/llm-mocking.md.
  - Plan 04 (demo seed POL-01/02): `faker>=40,<41` is in backend runtime; seed CLI works post-`make demo`.
  - Plan 05 (cassette layer TEST-05): `pytest-recording` + `vcrpy` are in dev extras; ready to wire `vcr_config` fixture.
  - Plan 06 (Playwright TEST-04): the `[data-msg-status="complete"]` selector + `onResponseEnd` callback are locked contract points.
  - Plans 07-08 (deviation tests + FORK_CHECKLIST + DEMO.md): independent of probe contracts.

- **Macroscopic project posture:** The Pitfall #4 macOS overlay-fs inode race is mitigated for the duration of Phase 8 — every later plan editing pyproject.toml can call `make sync-deps`. The alembic-versions-out-of-sync papercut is retired entirely (plans 04-04 / 04-06 / 06-01 / 06-03 documented this as deferred to Phase 8; deferred-items closed).

- **No blockers.** Backend suite: 353 passed + 1 skipped (no regressions). CRM suite: 55 passed + 1 skipped (no regressions). `make sync-deps` exits 0 with the documented stdout marker.

## Self-Check: PASSED

All 9 modified files exist on disk. All 4 commit hashes (`4dbeeea`, `d31aa94`, `129a055`, `e89dabc`) are present in `git log --oneline --all`. No missing items.

---
*Phase: 08-observability-tooling-containerisation-demo-hardening*
*Completed: 2026-05-18*
