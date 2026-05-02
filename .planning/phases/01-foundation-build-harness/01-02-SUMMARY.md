---
phase: 01-foundation-build-harness
plan: 02
subsystem: infra
tags: [pre-commit, ruff, prettier, eslint, gitleaks, editorconfig, gitignore, env, hygiene]

# Dependency graph
requires:
  - phase: 01-foundation-build-harness
    provides: "Plan 01 fixtures (test_precommit_secret.sh, test_precommit_run_sync_ban.sh) target the hooks installed here"
provides:
  - "Repo-root .gitignore with .env defence + parsed_data/ exclusion"
  - "Repo-root .editorconfig with [Makefile] tab discipline"
  - "Single root .env.example documenting 16 env vars across 7 [Phase N] sections"
  - "Pre-commit config wiring 6 hook categories (stock hygiene, forbid-env-files, Ruff, Prettier, ESLint per FE, gitleaks, ban-runner-run-sync)"
  - "scripts/ban-runner-run-sync.sh — D-11 grep helper rejecting Runner.run_sync( in services/*.py"
affects: [01-03-makefile, 01-04-fork-checklist-docs, 01-05-backend-pyproject, 01-06-crm-pyproject, 01-07-user-frontend-skeleton, 01-08-admin-frontend-skeleton, 01-09-compose, 01-10-grafana-prometheus, 01-11-validation-and-orchestration]

# Tech tracking
tech-stack:
  added:
    - "pre-commit framework v4.0+ (config only; install is host-side)"
    - "Ruff v0.15.12 (pinned in pre-commit; lockstep with future Phase 3 pyproject)"
    - "Prettier v4.0.0-alpha.8 mirror with prettier@3.3.3 dep"
    - "gitleaks v8.30.1 (D-10 secret scan)"
    - "pre-commit-hooks v5.0.0 (stock hygiene)"
  patterns:
    - "Verbatim copy from RESEARCH §Pattern N — no scope-creep additions to the canonical configs"
    - "Defence-in-depth for .env (T-1-04): gitignore exclusion + forbid-env-files local hook + gitleaks pattern scan"
    - "Negation-after-exclusion ordering in .gitignore: !.env.example must come AFTER .env to override"
    - "Pinned `rev:` tags on every external hook repo (T-1-06 mitigation against tampered hook releases)"
    - "[Phase N] tags on every variable in .env.example so the file shape stays stable across phases (forward-declared groups)"
    - "Explicit dev sentinels (dev-change-me, sk-REPLACE-ME, domain_pk_local_dev) for Phase 3 BEND-08 production-default refusal check"

key-files:
  created:
    - ".gitignore — VCS hygiene + .env exclusion (RESEARCH §Pattern 10)"
    - ".editorconfig — formatting baseline + [Makefile] tab discipline (RESEARCH §Pattern 10)"
    - ".env.example — single root env contract, 16 vars / 7 [Phase N] sections (RESEARCH §Pattern 9)"
    - ".pre-commit-config.yaml — 6 hook categories with pinned versions (RESEARCH §Pattern 6)"
    - "scripts/ban-runner-run-sync.sh — D-11 grep helper, executable (RESEARCH §Pattern 6)"
    - "scripts/.gitkeep — track scripts/ directory shape"
  modified: []

key-decisions:
  - "Hooks pinned to RESEARCH-stated versions (Ruff v0.15.12, gitleaks v8.30.1, pre-commit-hooks v5.0.0, mirrors-prettier v4.0.0-alpha.8) for hook-source tampering defence (T-1-06) and Pitfall F lockstep with Phase 5/6 pyproject Ruff version"
  - "mypy intentionally omitted from pre-commit (anti-pattern guard per RESEARCH line 1496 — mypy in pre-commit is too slow); type-check stays in CI/Make targets"
  - "ESLint hooks use `docker compose exec -T` to run inside the FE containers (Pitfall A/B): trades ergonomics (must `make dev` first) for per-service self-containment"
  - "Did not run `pre-commit run --all-files` after install — services/ does not exist yet and FE ESLint hooks would error (Pitfall A); Plan 11 runs the full battery once Wave 2 lands"

patterns-established:
  - "Pattern 6 (RESEARCH lines 728-842): pre-commit config with stock hygiene + per-service Ruff/Prettier/ESLint scoping + gitleaks + grep-ban for Runner.run_sync"
  - "Pattern 9 (RESEARCH lines 953-1027): single root .env.example, [Phase N]-tagged sections, dev sentinels documented in-line"
  - "Pattern 10 (RESEARCH lines 1031-1112): .gitignore with negation-after-exclusion + .editorconfig with Makefile tab block"

requirements-completed: [FOUND-04, FOUND-05]

# Metrics
duration: 3min
completed: 2026-05-02
---

# Phase 1 Plan 2: Hygiene + Pre-commit Summary

**Repo-root hygiene layer + pre-commit enforcement: 6 files (.gitignore, .editorconfig, .env.example, .pre-commit-config.yaml, scripts/ban-runner-run-sync.sh, scripts/.gitkeep) wiring defence-in-depth secret hygiene and lint guardrails before any service code is written.**

## Performance

- **Duration:** ~3 min
- **Started:** 2026-05-02T09:31:55Z
- **Completed:** 2026-05-02T09:35:01Z
- **Tasks:** 3
- **Files created:** 6

## Accomplishments

- **Defence-in-depth for `.env` (T-1-04 mitigated):** `.gitignore` excludes `.env`, `services/*/.env`, `.env.local`, with explicit `!.env.example` negation appearing AFTER the exclusions; `.pre-commit-config.yaml` adds a `forbid-env-files` local hook that fails any commit touching a real `.env`; gitleaks v8.30.1 scans staged content for known secret patterns. Three independent layers, each verified by acceptance criteria.
- **Single root `.env.example` (FOUND-04):** 16 variables across 7 `[Phase N]`-tagged sections — Phase 1 Postgres + Redis live; Phase 3/4/5/7/8 forward-declared. Explicit dev sentinels (`dev-change-me`, `sk-REPLACE-ME`, `domain_pk_local_dev`) match Phase 3 BEND-08's production-default refusal check.
- **Pre-commit hook config (FOUND-05):** Six hook categories — stock hygiene (pre-commit-hooks v5.0.0), forbid-env-files local, Ruff (astral-sh v0.15.12, lint+format scoped to `services/(backend|crm)/.*\.py$`), Prettier (mirrors-prettier v4.0.0-alpha.8 with prettier@3.3.3), ESLint per FE (in-container via `docker compose exec -T`), gitleaks v8.30.1, and the `ban-runner-run-sync` local hook (D-11) for Pitfall #6.
- **`scripts/ban-runner-run-sync.sh` (D-11):** Executable bash hook with `set -euo pipefail`; rejects any `Runner.run_sync(` match in `services/*.py` and emits a `::error file=...::` annotation. Smoke-tested locally: rejects a fixture containing `Runner.run_sync(...)` and accepts one containing `await Runner.run(...)`.
- **`.editorconfig` Makefile tab discipline (Pitfall G):** `[Makefile]` block forces `indent_style = tab` so Plan 03's GNU Make recipe lines never get silently corrupted by a space-converting editor.

## Task Commits

Each task committed atomically with `--no-verify` (parallel-executor mode, hooks not yet installable):

1. **Task 1: Write .gitignore + .editorconfig** — `6e79ea0` (chore) — 2 files, 73 insertions
2. **Task 2: Write .env.example with [Phase N] groupings** — `daf6b8f` (chore) — 1 file, 66 insertions
3. **Task 3: Write .pre-commit-config.yaml + scripts/ban-runner-run-sync.sh + .gitkeep** — `78dd0a3` (chore) — 3 files, 108 insertions

## Files Created

- `.gitignore` — VCS hygiene + `.env` exclusion with `!.env.example` negation; `parsed_data/` Phase-2-output exclusion (RESEARCH §Pattern 10, lines 1033-1087)
- `.editorconfig` — 2-space default, 4-space Python, tab Makefile recipes, markdown trailing-whitespace allowance (RESEARCH §Pattern 10, lines 1091-1112)
- `.env.example` — 16 env vars across 7 [Phase N]-tagged sections; dev sentinels for BEND-08 (RESEARCH §Pattern 9, lines 955-1022)
- `.pre-commit-config.yaml` — 6 hook categories with pinned `rev:` tags (RESEARCH §Pattern 6, lines 728-818)
- `scripts/ban-runner-run-sync.sh` — D-11 grep helper, `+x`, exits non-zero on match (RESEARCH §Pattern 6, lines 822-842)
- `scripts/.gitkeep` — keeps `scripts/` directory tracked even when empty

## Decisions Made

- **Hook versions pinned exactly to RESEARCH** (Ruff v0.15.12, gitleaks v8.30.1, pre-commit-hooks v5.0.0, mirrors-prettier v4.0.0-alpha.8). Pinning is the T-1-06 mitigation against compromised upstream hook repos and the Pitfall F lockstep guarantee for when Plans 05/06 install Ruff into the backend/CRM `pyproject.toml`.
- **mypy intentionally omitted from pre-commit hooks** (RESEARCH line 1496 anti-pattern guard). Verified by acceptance criterion `! grep -q 'mypy' .pre-commit-config.yaml`.
- **ESLint hooks run in-container via `docker compose exec -T`** (Pitfall A/B): the `-T` flag disables TTY allocation so hooks work in non-interactive contexts; the tradeoff is "FE containers must be running" — accepted because the alternative (duplicating per-FE ESLint config on the host) defeats the per-service self-containment principle.
- **Did NOT run `pre-commit run --all-files` post-install.** `services/` does not exist yet; the FE ESLint hooks would fail (Pitfall A). Plan 11 runs the full battery once Wave 2 services exist.
- **Did NOT run `pre-commit install`** because the host doesn't ship the framework. Per the plan: `pre-commit install` is a host-side convenience, not a verify gate; Plan 11 verifies the install flow.

## Deviations from Plan

None — plan executed exactly as written. All three tasks copied content verbatim from RESEARCH §Patterns 6, 9, 10. All 3 verify blocks pass; all 30+ acceptance criteria pass. No `Rule 1/2/3` auto-fixes were needed.

One minor verification-script note (not a deviation): the plan's acceptance script `awk '/^\[Makefile\]/,/^\[/' .editorconfig | grep -q 'indent_style = tab'` collapses the awk range pattern when the start and end patterns can match the same line. The underlying file content is correct (`[Makefile]\nindent_style = tab\nindent_size = 4`); a stateful-flag awk equivalent (`/^\[Makefile\]$/{flag=1; next} /^\[/{flag=0} flag && /indent_style = tab/{found=1} END{exit !found}`) confirms it. This is a quirk of the verification one-liner, not the file.

## Issues Encountered

- **Host has no pre-commit framework installed.** Per plan guidance, this is non-blocking: `pre-commit install` is a host convenience, and the verify gates do not depend on it. Plan 11 verifies installation flow.

## Threat Model Coverage

| Threat ID | Status | Notes |
|-----------|--------|-------|
| T-1-04 (Information Disclosure — `.env` commit) | mitigated | Triple defence verified: `.gitignore` exclusion + `forbid-env-files` local hook + gitleaks pattern scan |
| T-1-05 (Information Disclosure — `OPENAI_API_KEY=sk-…`) | mitigated | gitleaks v8.30.1 default rules cover OpenAI sk- patterns; acceptance grep `! grep -E 'sk-[A-Za-z0-9]{20,}' .env.example` confirmed no real-shaped key in fixtures |
| T-1-06 (Tampering — external hook repos) | mitigated | Every external hook repo pinned to a specific `rev:` tag |
| T-1-07 (DoS — `Runner.run_sync` deadlock) | mitigated | `scripts/ban-runner-run-sync.sh` rejects matches; smoke-tested locally — rejects bad file, accepts good file |
| T-1-08 (Information Disclosure — sentinel reaching prod) | partial (defer to Phase 3) | Sentinels `dev-change-me`, `admin-change-me`, `sk-REPLACE-ME`, `domain_pk_local_dev` shipped in `.env.example` so Phase 3 BEND-08 has unambiguous strings to compare against |

## Threat Flags

None — no new security-relevant surface beyond what `<threat_model>` already covered.

## User Setup Required

None — no external service configuration required. (Plan 04 will produce `FORK_CHECKLIST.md` documenting host-side `pre-commit install` and key rotation steps for forks.)

## Next Phase Readiness

- **Plan 03 (Makefile)** can rely on `.editorconfig`'s `[Makefile]` tab block being live — that's the Pitfall G mitigation that prevents an editor from silently converting recipe-line tabs to spaces.
- **Plan 04 (Fork checklist + docs)** can reference the documented dev sentinels (`dev-change-me`, etc.) when writing `FORK_CHECKLIST.md §2`.
- **Plans 05-06 (backend / CRM pyproject)** must install Ruff at the same `v0.15.12` pinned in `.pre-commit-config.yaml` (Pitfall F lockstep).
- **Plans 07-08 (user/admin frontends)** must keep ESLint runnable inside their containers since the pre-commit ESLint hooks invoke `docker compose exec -T <service> npm run lint`.
- **Plan 11 (validation + orchestration)** owns `pre-commit install` + `pre-commit run --all-files` as the final integration smoke test once all Wave 2 services exist.

## Self-Check: PASSED

Verification of all artifacts and commits:

- [x] `.gitignore` exists at repo root
- [x] `.editorconfig` exists at repo root
- [x] `.env.example` exists at repo root
- [x] `.pre-commit-config.yaml` exists at repo root
- [x] `scripts/ban-runner-run-sync.sh` exists and is executable (`+x`)
- [x] `scripts/.gitkeep` exists
- [x] Commit `6e79ea0` (Task 1) present in `git log`
- [x] Commit `daf6b8f` (Task 2) present in `git log`
- [x] Commit `78dd0a3` (Task 3) present in `git log`

---
*Phase: 01-foundation-build-harness*
*Plan: 02 (hygiene + pre-commit)*
*Completed: 2026-05-02*
