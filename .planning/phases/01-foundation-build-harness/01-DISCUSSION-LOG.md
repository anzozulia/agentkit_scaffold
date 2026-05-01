# Phase 1: Foundation & Build Harness - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in `01-CONTEXT.md` — this log preserves the alternatives considered.

**Date:** 2026-05-02
**Phase:** 1-Foundation & Build Harness
**Areas discussed:** Service skeleton depth, Makefile target catalog & namespacing
**Areas not selected (Claude's discretion):** Pre-commit toolchain specifics, `org_id` + FORK_CHECKLIST documentation form

---

## Service skeleton depth

### Q1: What should `make demo` actually do at end of Phase 1?

| Option | Description | Selected |
|--------|-------------|----------|
| Healthy stubs | All 4 service containers come up green via healthcheck stubs. Postgres + Redis healthy. Apps don't do real work yet — but the demo walkthrough shape exists from day one. | ✓ |
| Compose but inert | Stack composes; service containers run but print "will be implemented in Phase X" messages. Lighter Phase 1 footprint. | |
| Defer to Phase 8 | Phase 1 leaves `services/*/` as structural placeholders only. `make demo` prints a "Not yet — see Phase 8" notice. | |

**User's choice:** Healthy stubs (Recommended).
**Notes:** Aligns with FOUND-08, which maps "git clone → make demo works on a developer laptop" to Phase 1.

---

### Q2: For Python service stubs (backend + CRM), how much pattern-establishing code lives in them?

| Option | Description | Selected |
|--------|-------------|----------|
| Bare /health | `app/main.py` = `FastAPI()` + `GET /health`. Phase 3 introduces app factory, pydantic-settings, structlog, /metrics. | ✓ |
| Health + .env wiring demo | Bare /health + a 5-line Settings (pydantic-settings) reading 1–2 env vars. Phase 3 expands. | |
| Full structural seam | Bare /health + Settings + structlog JSON + Prometheus instrumentator. Phase 3 only adds DB/auth on top. | |

**User's choice:** Bare /health (Recommended).
**Notes:** Phase 1 = conventions, not application code. Keep BEND-* work in Phase 3.

---

### Q3: For the two frontends, do we fork from upstream in Phase 1, or scaffold blank Vite shells?

| Option | Description | Selected |
|--------|-------------|----------|
| Blank Vite shells | `npm create vite` per FE: React 19 + TS + Tailwind, single placeholder page. Phase 7 performs upstream forks. UFE-01/AFE-01 stay in Phase 7. | ✓ |
| Fork upstream now | Pull OpenAI `customer-support` sample and TailAdmin free in Phase 1. Phase 7 only customizes. | |
| Static HTML placeholders | Skip Vite; serve static `index.html` from nginx in each FE container. Defers React/Vite/Tailwind tooling to Phase 7. | |

**User's choice:** Blank Vite shells (Recommended).
**Notes:** Tailwind 3.4 (user) and Tailwind 4 (admin) version pinning still happens here per Pitfall #24, but real upstream forks are deferred to Phase 7 to avoid taking on UFE-01/AFE-01 scope and to avoid potential re-fork churn.

---

### Q4: Where do per-service Dockerfiles live at end of Phase 1?

| Option | Description | Selected |
|--------|-------------|----------|
| Real multi-stage Dockerfiles | Each service ships its production-shape Dockerfile from day one. Phase 8 only tunes. | ✓ |
| Dev-only Dockerfile | Single-stage Dockerfile running the dev server. Phase 8 introduces multi-stage prod variant. | |
| No Dockerfile, compose `image:` only | Compose pulls base images and runs commands inline. Phase 3+ retrofits Dockerfiles. | |

**User's choice:** Real multi-stage Dockerfiles (Recommended).
**Notes:** Image structure is part of the fork story — calcify it now.

---

### Q5: How is the docker-compose dev/demo split structured at end of Phase 1?

| Option | Description | Selected |
|--------|-------------|----------|
| Base + override | `docker-compose.yml` (production-shape) + `docker-compose.override.yml` (dev hot-reload). `make dev` uses both, `make demo` uses base only. Phase 8 adds explicit `docker-compose.demo.yml` if needed. | ✓ |
| Three files now | All three (`docker-compose.yml` + `override.yml` + `demo.yml`) in Phase 1 with stub `demo.yml`. | |
| Single compose file | Just `docker-compose.yml`; both `make demo` and `make dev` invoke it. No dev/demo split. | |

**User's choice:** Base + override (Recommended).
**Notes:** Standard Compose pattern — `override.yml` is loaded automatically when you run `docker compose up`, and `make demo` opts out by passing `-f docker-compose.yml` only.

---

## Makefile target catalog & namespacing

### Q1: What set of targets does `make help` list at end of Phase 1?

| Option | Description | Selected |
|--------|-------------|----------|
| Lifecycle + dev loop | ~18–20 targets covering full lifecycle. Targets without behavior yet print "Lands in Phase X" notice. | ✓ |
| Phase-1 essential only | ~9 targets only (`help, demo, dev, up, down, lint, fmt, test, clean`). Other targets get added by the phase that introduces their behavior. | |
| Custom (user describes) | User specifies a different list. | |

**User's choice:** Lifecycle + dev loop (Recommended).
**Notes:** Establishes the full Make surface in Phase 1; later phases only fill behavior. Avoids `make help` growing visibly across phases.

---

### Q2: How are per-service Make targets named?

| Option | Description | Selected |
|--------|-------------|----------|
| Dotted: `make backend.test` | Pattern: `<service>.<action>`. Tab-completion groups by service. | |
| Hyphenated: `make test-backend` | Pattern: `<action>-<service>`. Tab-completion groups by action. Common in OSS. | ✓ |
| Service env var: `make test SERVICE=backend` | One generic target per action, taking `SERVICE=` arg. Cleanest help output but verbose. | |

**User's choice:** Hyphenated (`<action>-<service>`).
**Notes:** Diverged from the recommended dotted option. Honor exactly — readers will type `test-backend`, `lint-admin-frontend`, `migrate-crm`.

---

### Q3: When `make test-backend` runs, how does the root Makefile execute pytest?

| Option | Description | Selected |
|--------|-------------|----------|
| Compose exec | `docker compose exec backend uv run pytest`. Container is canonical execution environment. Aligns with FOUND-08. | ✓ |
| Local cd-into-service | `cd services/backend && uv run pytest`. Faster iteration but requires host Python/uv. | |
| Hybrid | Compose for build/run, local for lint/test. Adds documentation burden. | |

**User's choice:** Compose exec (Recommended).
**Notes:** Single canonical execution environment. Honors "Docker required, nothing else installed globally" (FOUND-08). Pre-condition for any per-service target: containers must be up (`make up` or `make dev`).

---

### Q4: What does "branch policy and worktree conventions wired into the Makefile" mean concretely?

| Option | Description | Selected |
|--------|-------------|----------|
| Doc + agnostic Makefile | Branch policy in `docs/branching.md`. Makefile has no `worktree.*` targets — works correctly from any worktree. | ✓ |
| Make targets wrap GSD | `make wt-new`, `make wt-list`, `make wt-rm` thin-wrap `gsd-sdk` worktree commands. | |
| Custom branching scheme | User describes. | |

**User's choice:** Doc + agnostic Makefile (Recommended).
**Notes:** Avoids reinventing GSD's worktree tooling. The "wired into the Makefile" language in Phase 1 SC5 is satisfied by `make demo` / `make dev` working cleanly from any worktree, not by re-implementing GSD as Make wrappers.

---

## Claude's Discretion

The user did not select these gray areas. Captured as **D-10 through D-14** in `01-CONTEXT.md`:

- **D-10** Pre-commit secret scanner (gitleaks vs detect-secrets) — researcher/planner picks
- **D-11** `Runner.run_sync` ban implementation (Ruff `flake8-tidy-imports` `banned-api` first; grep-hook fallback)
- **D-12** `org_id` convention captured as ADR (`docs/adr/0001-org-id-convention.md`); optional Claude project skill referencing it
- **D-13** `FORK_CHECKLIST.md` skeleton structure — five sections (Replace dummy CRM, Rotate secrets, Wipe demo data, Adjust posture, Re-fork or pin frontends)
- **D-14** Layered LLM-mocking strategy doc (`docs/testing/llm-mocking.md` or ADR — researcher's pick); concrete cassette tooling lands in Phase 8 (TEST-05)

## Deferred Ideas

None new from the discussion — every selected gray area stayed inside Phase 1 boundary. Implicit deferrals (already mapped in ROADMAP.md) listed in `01-CONTEXT.md` `<deferred>` section.
