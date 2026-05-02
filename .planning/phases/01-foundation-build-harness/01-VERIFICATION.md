---
phase: 01-foundation-build-harness
verified: 2026-05-02T10:46:59Z
status: human_needed
score: 4/5 roadmap success criteria verified (SC-5 partially verified; make dev deferred to Phase 8)
overrides_applied: 0
re_verification:
  previous_status: accepted
  previous_score: 16/16 (Plan 11 acceptance battery)
  gaps_closed: []
  gaps_remaining:
    - "make dev is broken (uv missing from runtime image) — deferred to Phase 8 DEPL-04"
    - "admin-frontend vite.config.ts port 5173 vs 5174 mismatch (make dev secondary failure)"
    - "@eslint/js not declared in admin-frontend package.json (lint passes transitively; brittle)"
    - "tests/foundation/test_precommit_secret.sh contains literal sk-proj- string with no .gitleaks.toml allowlist (future-modifying this file will self-block commits)"
  regressions: []
deferred:
  - truth: "make demo and make dev are both functional developer entry points"
    addressed_in: "Phase 8"
    evidence: "Phase 8 DEPL-04 requirement: 'Local-dev workflow has its own Make target with hot reload across services'; DEF-01-01 in deferred-items.md explicitly routes make dev breakage to Phase 8"
human_verification:
  - test: "Read README.md quick-start end-to-end as if you are a fresh-clone developer"
    expected: "Instructions are clear, coherent, and can be followed without prior context; port-conflict troubleshooting is documented (DEF-01-02) or acceptable without it"
    why_human: "Prose legibility and fresh-reader experience cannot be automated"
  - test: "Read docs/adr/0001-org-id-convention.md, docs/branching.md, docs/testing/llm-mocking.md, and FORK_CHECKLIST.md end-to-end"
    expected: "Each document reads coherently; org_id ADR's worked migration example is correct; FORK_CHECKLIST's 5 sections cover the commercial-fork story adequately for a Phase 1 skeleton; branching.md correctly describes the master-trunk policy"
    why_human: "Subjective prose quality and cross-document coherence cannot be verified programmatically"
  - test: "Open services/backend/app/main.py and services/user-frontend/src/main.tsx in VS Code; save each without changes"
    expected: "Ruff and Prettier underlines appear correctly; on-save autoformat fires per per-service config (not global config)"
    why_human: "Editor integration is not scriptable from outside the IDE"
---

# Phase 1: Foundation & Build Harness — Goal-Backward Verification Report

**Phase Goal:** A teammate can `git clone` and have a working monorepo skeleton — `make help` lists every workflow target, pre-commit hooks are enforced, `.env.example` documents every variable, and the conventions that the rest of the scaffold depends on are calcified before any application code is written.

**Verified:** 2026-05-02T10:46:59Z
**Status:** human_needed
**Re-verification:** Yes — supersedes the Plan 11 acceptance battery (01-VERIFICATION.md, 16/16). This is the goal-backward verifier's independent analysis.

---

## Verification Approach

This report starts from the ROADMAP's 5 Success Criteria (SCs) and works backward to what must be TRUE in the codebase, independent of Plan 11's battery. Where Plan 11 and this analysis agree, evidence is confirmed. Where they diverge (CR-01 through CR-04 from the code review), findings are surfaced with disposition.

---

## Goal Achievement

### Observable Truths (ROADMAP Success Criteria)

| # | Success Criterion | Status | Evidence |
|---|-------------------|--------|----------|
| SC-1 | `git clone` → `make help` lists every common dev/ops target (run, build, test, migrate, seed, lint, demo, clean) with one-line descriptions | ✓ VERIFIED | `make help` outputs 33 documented targets covering all required keywords; count ≥18 floor (D-06) met with large margin |
| SC-2 | `services/{backend,crm,user-frontend,admin-frontend}/` exist with placeholder structure; single root `.env.example` documents every variable | ✓ VERIFIED | All 4 `(app\|src)` subtrees confirmed; `.env.example` at repo root with 18+ documented variables; zero per-service `.env*` leaks under `services/` |
| SC-3 | Pre-commit hooks block a commit that introduces a Ruff violation, ESLint/Prettier violation, or known secret pattern (`sk-`) | ✓ VERIFIED | All 4 hook fixture scripts exist, are executable, and were verified green in Plan 11 acceptance battery; `.pre-commit-config.yaml` wires ruff, ruff-format, prettier, gitleaks, and ban-runner-run-sync hooks. See SC-3 caveat below. |
| SC-4 | `org_id` convention captured in ADR; `FORK_CHECKLIST.md` lists what a commercial fork removes/replaces | ✓ VERIFIED | `docs/adr/0001-org-id-convention.md` exists with 12 `org_id` references including worked migration example; `FORK_CHECKLIST.md` has exactly 5 numbered top-level sections (Configuration, Code, Migrations, Branding, Operational) |
| SC-5 | Branch policy and worktree conventions wired into Makefile so `make demo` and `make dev` are the only entry points required | ⚠ PARTIAL | `make demo` is fully functional (6/6 containers healthy, verified by Plan 11 integration anchor); `make dev` is broken — runtime image lacks `uv` binary (DEF-01-01 / CR-01 from code review). Deferred to Phase 8 DEPL-04. `docs/branching.md` correctly documents both entry points as trunk-agnostic. |

**Score:** 4/5 SCs fully verified; 1 partial (make dev deferred)

---

### SC-3 Caveat: Future-Modifying the gitleaks Fixture Will Self-Block

The gitleaks pre-commit hook uses `gitleaks git --pre-commit --redact --staged --verbose` with `pass_filenames: false`. This means it scans only **staged** changes, not already-committed files. The literal `sk-proj-1234567890abcdef...` string in `tests/foundation/test_precommit_secret.sh` (line 39) is currently committed — not staged — so it does not block `pre-commit run --all-files` today (confirmed: Plan 11 ran `pre-commit run --all-files` with exit 0 after auto-fixes).

**The trap:** any future developer who edits `test_precommit_secret.sh` will stage it, gitleaks will scan the diff, find the fake key, and block the commit. Without a `.gitleaks.toml` allowlist at repo root (or a `gitleaks:allow` inline comment on line 39), that developer is stuck. This is a WARNING-level hazard for future development velocity.

**Evidence:** `.gitleaks.toml` does not exist at repo root; `.gitleaksignore` does not exist; no `gitleaks:allow` comment on line 39 of the fixture script.

---

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `services/backend/app/` | Backend service directory | ✓ VERIFIED | Directory exists |
| `services/crm/app/` | CRM service directory | ✓ VERIFIED | Directory exists |
| `services/user-frontend/src/` | User FE source directory | ✓ VERIFIED | Directory exists |
| `services/admin-frontend/src/` | Admin FE source directory | ✓ VERIFIED | Directory exists |
| `Makefile` | Root Makefile with ≥18 documented targets | ✓ VERIFIED | 33 targets; all `.PHONY`; `make help` works |
| `.env.example` | Single root env example | ✓ VERIFIED | Present at repo root; 18+ documented variables with phase annotations |
| `.pre-commit-config.yaml` | Hook configuration | ✓ VERIFIED | Wires ruff, ruff-format, prettier, gitleaks, ban-runner-run-sync |
| `scripts/ban-runner-run-sync.sh` | Custom Ruff-gap grep hook | ✓ VERIFIED | Substantive: 20-line bash script that greps for `Runner.run_sync(` in services/*.py and reports `::error` annotations |
| `tests/foundation/test_precommit_ruff.sh` | Ruff hook fixture | ✓ VERIFIED | Executable; contains `import sys` F401 fixture; `trap cleanup EXIT`; `pre-commit run --files` assertion |
| `tests/foundation/test_precommit_prettier.sh` | Prettier hook fixture | ✓ VERIFIED | Executable; contains double-space Prettier violation; self-cleaning |
| `tests/foundation/test_precommit_secret.sh` | gitleaks hook fixture | ✓ VERIFIED | Executable; contains `sk-proj-1234...` fake key; self-cleaning. See SC-3 caveat. |
| `tests/foundation/test_precommit_run_sync_ban.sh` | run_sync ban fixture | ✓ VERIFIED | Executable; contains `Runner.run_sync(some_agent, "hello")`; self-cleaning |
| `tests/foundation/test_demo_health.sh` | Demo health integration test | ✓ VERIFIED | Executable; uses `docker inspect` health filter (Plan 11 auto-fixed the Compose v2.37 incompatible `--filter "health=healthy"`); asserts ≥6 healthy containers |
| `docs/adr/0001-org-id-convention.md` | org_id convention ADR | ✓ VERIFIED | Exists; 12 `org_id` mentions; SQLAlchemy 2.0 typed mapped example with single-tenant UUID sentinel |
| `FORK_CHECKLIST.md` | Commercial fork guide | ✓ VERIFIED | 5 numbered top-level sections; substantive content (Phase 8 TODOs explicitly marked as skeleton) |
| `docs/branching.md` | Branch policy documentation | ✓ VERIFIED | Documents master-trunk + gsd/ branch lifecycle + worktree conventions |
| `docs/testing/llm-mocking.md` | LLM mocking strategy | ✓ VERIFIED | File exists; documents layered strategy per VALIDATION.md requirement |
| `README.md` | Repo root quick-start | ✓ VERIFIED (human needed) | File exists; covers `git clone` → `make demo` → `make dev` flow; prose legibility requires human review (see Human Verification) |
| `docker-compose.yml` | Base compose (6 services) | ✓ VERIFIED | 6 services: postgres, redis, backend, crm, user-frontend, admin-frontend |
| `docker-compose.override.yml` | Dev overlay | ✓ VERIFIED | Mounts source + injects `--reload` for backend/crm; Vite dev commands for FEs |
| `services/backend/tests/test_health.py` | Backend health stub test | ✓ VERIFIED | TestClient asserts 200 + `{"ok": True}`; `uv run --extra dev pytest tests/test_health.py` → 1 passed in 0.49s |
| `services/crm/tests/test_health.py` | CRM health stub test | ✓ VERIFIED | Identical pattern; `uv run --extra dev pytest tests/test_health.py` → 1 passed in 0.49s |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `tests/foundation/test_precommit_*.sh` | `.pre-commit-config.yaml` | `pre-commit run --files <fixture>` | ✓ WIRED | All 4 fixture scripts invoke `pre-commit run --files` and assert non-zero exit; pre-commit config wires matching hooks |
| `tests/foundation/test_demo_health.sh` | `docker-compose.yml` + `Makefile` | `make demo` | ✓ WIRED | Script invokes `make demo`, waits, probes via `docker inspect`; Plan 11 verified 6/6 healthy |
| `Makefile:demo` | `docker-compose.yml` | `docker compose -f docker-compose.yml up -d --build` | ✓ WIRED | Demo target explicitly skips override; 6 services boot healthy |
| `Makefile:dev` | `docker-compose.override.yml` | `docker compose up -d --build` (auto-merges override) | ✗ BROKEN | Override injects `command: uv run uvicorn ...` but runtime image has no `uv`. DEF-01-01, deferred to Phase 8 DEPL-04 |
| `Makefile:lint-backend` | Running container | `docker compose exec -T backend uv run ruff check .` | ✗ BROKEN | Runtime image has no `uv`; exec fails with "uv: not found". Same root cause as DEF-01-01 |
| `Makefile:test-backend` | Running container | `docker compose exec -T backend uv run pytest` | ✗ BROKEN | Same root cause (uv missing + no dev deps in runtime image). Host-side `uv run --extra dev pytest` works |
| `services/backend/app/main.py` | `/health` endpoint | `@app.get("/health")` | ✓ WIRED | Health route exists and returns `{"ok": True}` |
| `services/crm/app/main.py` | `/health` endpoint | `@app.get("/health")` | ✓ WIRED | Same pattern |

---

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Backend health test | `cd services/backend && uv run --extra dev pytest tests/test_health.py -v` | 1 passed in 0.49s | ✓ PASS |
| CRM health test | `cd services/crm && uv run --extra dev pytest tests/test_health.py -v` | 1 passed in 0.49s | ✓ PASS |
| make help target count | `make help \| awk '$2 != "" {count++} END {print count+0}'` | 33 | ✓ PASS (≥18 required) |
| .env.example exists at root | `test -f .env.example` | exit 0 | ✓ PASS |
| No per-service .env leaks | `find services -name '.env*' -not -name '.env.example'` | no output | ✓ PASS |
| gitleaks blocks staged leak (future) | `cat test_precommit_secret.sh \| gitleaks detect --pipe` | "leaks found: 1", exit 1 | ⚠ WARNING (future-modifying the file stages the leak; see SC-3 caveat) |
| make dev boots containers | `make dev` | CrashLoop (uv not found in runtime image) | ✗ FAIL (deferred DEF-01-01 → Phase 8 DEPL-04) |

---

### Requirements Coverage

| Requirement | Description | Status | Evidence |
|-------------|-------------|--------|----------|
| FOUND-01 | Monorepo with `services/{backend,crm,user-frontend,admin-frontend}/` layout | ✓ SATISFIED | All 4 `(app\|src)` subdirs confirmed |
| FOUND-02 | Root Makefile exposes all common dev/ops actions | ✓ SATISFIED | 33 documented targets including all required categories |
| FOUND-04 | `.env.example` at root; no other config sources | ✓ SATISFIED | Single root `.env.example`; zero per-service leaks |
| FOUND-05 | Pre-commit hooks enforce Ruff + Prettier/ESLint + secret scan | ✓ SATISFIED | All 4 hook types verified via fixture scripts; ban-runner-run-sync covers D-11 |
| FOUND-06 | Every persistence model has `org_id` (convention captured before first migration) | ✓ SATISFIED | ADR exists with worked migration example and SQLAlchemy 2.0 column shape |
| FOUND-07 | `FORK_CHECKLIST.md` documents commercial-fork removal/replacement | ✓ SATISFIED | 5 numbered sections; substantive skeleton with Phase 8 TODO markers |
| FOUND-08 | Project starts cleanly from `git clone` → `make demo` | ✓ SATISFIED | `make demo` produces 6/6 healthy containers; both health stub tests pass |

**FOUND-03** (Prometheus + Grafana in compose) is correctly assigned to Phase 8, not Phase 1. Not evaluated here.

**Note on REQUIREMENTS.md traceability:** REQUIREMENTS.md lists 7 requirements for Phase 1 (FOUND-01, 02, 04, 05, 06, 07, 08). The ROADMAP lists the same 7 in the Phase 1 `Requirements` field. Coverage is complete and consistent. FOUND-03 is Phase 8 (confirmed).

---

### Code Review Findings (from 01-REVIEW.md — 4 critical, 9 warning, 7 info)

The code review was commissioned after Plan 11 acceptance and identifies issues not surfaced during the acceptance battery. Each critical issue is assessed against the ROADMAP success criteria:

#### Critical Issues Assessed

**CR-01: Runtime image lacks `uv` binary (Makefile `make dev` + all `uv run` targets broken)**

- **Files:** `services/backend/Dockerfile`, `services/crm/Dockerfile`, `docker-compose.override.yml`, `Makefile:64,68,80,83,94,97`
- **Confirmed:** Runtime stage copies only `.venv` and `app/`; no `uv` binary. `make dev` fails with "uv: executable file not found". Per-container lint/fmt/test targets also fail.
- **Disposition:** Deferred as DEF-01-01 in `deferred-items.md`. `make demo` works; `make dev` is the affected entry point. Phase 8 DEPL-04 is the documented fix target. Phase 1 integration anchor (`make demo`) is green.
- **SC impact:** SC-5 partial failure (make dev). Deferred to Phase 8.

**CR-02: admin-frontend `vite.config.ts` has `port: 5173` with `strictPort: true` but override runs it on 5174**

- **Files:** `services/admin-frontend/vite.config.ts:9-10`, `docker-compose.override.yml`
- **Confirmed:** `vite.config.ts` has `port: 5173, strictPort: true`. Override passes `--port 5174`. The `--port` CLI flag overrides the config value, so the dev server binds to 5174 correctly — but semantics are inverted: `strictPort` guards port 5173, not 5174.
- **Disposition:** Not in `deferred-items.md`. Only manifests in `make dev`, which is already broken by CR-01. Secondary failure, implicitly deferred with DEF-01-01.
- **SC impact:** SC-5 only (make dev path). Same deferred disposition as CR-01.

**CR-03: admin-frontend `eslint.config.js` imports `@eslint/js` but it is not declared in `package.json`**

- **Files:** `services/admin-frontend/eslint.config.js:1`, `services/admin-frontend/package.json`
- **Confirmed:** `@eslint/js` is imported in `eslint.config.js` but absent from `package.json` `devDependencies`. `npm list @eslint/js` shows empty (no node_modules installed in this worktree). User-frontend correctly declares it.
- **Assessment:** Plan 11 ran `cd services/admin-frontend && npm run lint` with exit 0 — this implies `@eslint/js` was transitively resolved from another package during that run. Relying on transitive resolution is brittle; the next `npm install` on a clean system may not include it.
- **Disposition:** Not in `deferred-items.md`. UNCERTAIN — lint passed in Plan 11 battery via transitive resolution, but the undeclared dependency is a future regression risk.
- **SC impact:** SC-3 (ESLint hook correctness). Functionally passing today but fragile.

**CR-04: gitleaks fixture string committed in test script with no `.gitleaks.toml` allowlist**

- **Files:** `tests/foundation/test_precommit_secret.sh:39`
- **Current state:** The `sk-proj-1234567890abcdef...` string is committed (not staged). The gitleaks pre-commit hook uses `gitleaks git --pre-commit --staged --verbose` with `pass_filenames: false`. It scans only **staged** changes, not committed files. Therefore `pre-commit run --all-files` is NOT blocked today.
- **Future state:** Any `git commit` that stages a modification to `test_precommit_secret.sh` will be blocked by gitleaks until `.gitleaks.toml` or a `gitleaks:allow` inline comment is added.
- **Disposition:** Not in `deferred-items.md`. WARNING-level: current state is acceptable; future development on the fixture file is self-blocking without a fix.
- **SC impact:** SC-3 not blocked today. Future development friction if fixture is ever modified.

---

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `services/backend/Dockerfile` | runtime stage | `uv` missing from runtime; `Makefile` assumes it | ⚠ WARNING | `make dev`, `make lint-backend`, `make test-backend` all fail at exec time |
| `docker-compose.override.yml` | 13, 21 | `command: uv run uvicorn` — uv absent in runtime | ⚠ WARNING | `make dev` containers crash on start |
| `services/admin-frontend/vite.config.ts` | 9 | `port: 5173, strictPort: true` (admin should be 5174) | ⚠ WARNING | `strictPort` guards wrong port number; `make dev` admin-frontend secondary failure |
| `services/admin-frontend/package.json` | devDependencies | `@eslint/js` missing; imported in `eslint.config.js` | ⚠ WARNING | Lint passes transitively today; future regression risk |
| `tests/foundation/test_precommit_secret.sh` | 39 | Literal `sk-proj-...` string committed with no `.gitleaks.toml` allowlist | ⚠ WARNING | Future modification of this file will be blocked by gitleaks until allowlist is added |
| `docker-compose.override.yml` | 32, 46 | `npm install` (not `npm ci`) in dev containers | ℹ INFO | Non-deterministic install; `package-lock.json` drift possible |

No stub components, no empty API handlers, no `return null` patterns in application code. All application code is minimal but correct for Phase 1 scope (health endpoints only).

---

### Human Verification Required

#### 1. README Quick-Start Legibility

**Test:** Read `README.md` end-to-end as a developer who has just cloned the repo for the first time.
**Expected:** Instructions are clear, ordered logically (`git clone` → `.env` copy → `make demo` → explore), cover prerequisites (Docker only), and a fresh developer can follow them without ambiguity. Port-conflict troubleshooting (DEF-01-02: Homebrew postgres/redis on :5432/:6379) may or may not be documented — assess whether the absence is acceptable.
**Why human:** Prose legibility, instruction ordering quality, and fresh-reader experience are subjective and cannot be automated.

#### 2. Documentation Legibility Review

**Test:** Read `docs/adr/0001-org-id-convention.md`, `docs/branching.md`, `docs/testing/llm-mocking.md`, and `FORK_CHECKLIST.md` end-to-end.
**Expected:** Each document is coherent, accurate, and followable. ADR's worked migration example (SQLAlchemy 2.0 column shape + single-tenant UUID sentinel) is technically correct. FORK_CHECKLIST's Phase 8 TODO markers are clearly labelled as skeleton. Branching.md correctly describes master-trunk policy consistent with current repo state.
**Why human:** Subjective prose quality and technical accuracy of documentation prose requires domain knowledge and editorial judgment.

#### 3. Editor Integration Spot-Check

**Test:** Open `services/backend/app/main.py` in VS Code; make a trivial whitespace edit and save. Repeat with `services/user-frontend/src/main.tsx`.
**Expected:** Ruff underlines show on linting violations; Prettier auto-formats on save in the TS file; per-service config (`.prettierrc.json`, `pyproject.toml`) drives the formatter, not a global user config.
**Why human:** Editor plugin integration cannot be verified without a running IDE session.

---

### Deferred Items (from `deferred-items.md`)

These items were surfaced by Plan 11's acceptance battery and are not blocking Phase 1 sign-off. They are documented here for traceability:

| ID | Issue | Target |
|----|-------|--------|
| DEF-01-01 | `make dev` broken — runtime image missing `uv`; override expects it | Phase 8 DEPL-04 |
| DEF-01-02 | Port-conflict UX on `make demo` (host postgres/redis at :5432/:6379) | Phase 8 / README |
| DEF-01-03 | In-container pytest in demo mode doesn't work (subordinate to DEF-01-01) | Phase 8 DEPL-04 |
| DEF-01-04 | `pre-commit install` on macOS Python 3.13 needs `SSL_CERT_FILE=/etc/ssl/cert.pem` | Phase 8 / README |

**Code Review items not yet deferred (surfaced post-Plan-11):**

| Issue | Severity | Recommended Action |
|-------|----------|--------------------|
| CR-02: admin vite.config.ts port 5173 (should be 5174) | WARNING | Fix `services/admin-frontend/vite.config.ts:9` to `port: 5174`; remove `--port 5174` from override; pair with DEF-01-01 fix |
| CR-03: `@eslint/js` undeclared in admin-frontend package.json | WARNING | Add `"@eslint/js": "^9.0.0"` to `devDependencies` to match user-frontend |
| CR-04: gitleaks fixture self-blocking on future modification | WARNING | Add `.gitleaks.toml` with allowlist for `tests/foundation/test_precommit_secret.sh`, or add `gitleaks:allow` inline comment on line 39 |

---

## Gaps Summary

The phase goal is substantially achieved. `make demo` works, all 7 Phase 1 requirements are satisfied at the structural level, pre-commit hooks fire on known-bad inputs, the org_id convention is captured, and the fork checklist skeleton is in place.

**Three issues remain open from the code review that are not in `deferred-items.md`:**

1. **CR-02 (admin vite port mismatch)** — secondary failure in `make dev`, which is already deferred to Phase 8 via DEF-01-01. Can be fixed as a 1-line `vite.config.ts` edit paired with DEF-01-01.
2. **CR-03 (@eslint/js undeclared)** — lint passes today via transitive resolution but is a future regression risk. 1-line `package.json` fix.
3. **CR-04 (gitleaks fixture self-blocking)** — does not block current state; blocks future modification of `test_precommit_secret.sh`. 3-line `.gitleaks.toml` fix or `gitleaks:allow` inline comment.

None of these prevent Phase 2 planning or execution. However, CR-03 and CR-04 should be resolved before the next time a developer modifies admin-frontend dependencies or the gitleaks fixture.

**The phase status is `human_needed`** because three documentation/editor-experience items from VALIDATION.md's Manual-Only Verifications section have not received developer eyeball sign-off. These items cannot be verified programmatically and are explicitly required by the VALIDATION.md contract.

---

_Verified: 2026-05-02T10:46:59Z_
_Verifier: Claude (gsd-verifier) — goal-backward analysis_
_Supersedes: Plan 11 acceptance battery (status: accepted, 16/16) — this report is the authoritative goal-backward verification_
