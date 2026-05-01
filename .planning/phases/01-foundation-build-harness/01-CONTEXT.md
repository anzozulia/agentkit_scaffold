# Phase 1: Foundation & Build Harness - Context

**Gathered:** 2026-05-02
**Status:** Ready for planning

<domain>
## Phase Boundary

Phase 1 calcifies the conventions every later phase depends on, *before* any application code is written:

- Monorepo layout: `services/{backend,crm,user-frontend,admin-frontend}/`, `infra/`, `scripts/`, `docs/`
- Single root `Makefile` — canonical entrypoint for every dev/ops action; every target `.PHONY`; `make help` mandatory
- Single root `.env` / `.env.example` — only config source; documents every variable across all services
- Pre-commit hooks — Ruff (Python), ESLint + Prettier (TS), secret scan, `Runner.run_sync` ban
- `org_id` convention captured (ADR) before the first migration runs
- `FORK_CHECKLIST.md` skeleton — what a commercial fork removes, replaces, or rotates
- Layered LLM-mocking strategy doc (concrete implementation lands in Phase 8)
- `make demo` and `make dev` are the only entry points required on a developer laptop (Docker required, nothing else installed globally)

**Out of scope for Phase 1** (covered by later phases):
- Application code — full FastAPI app factory + persistence (Phase 3), ChatKit integration (Phase 4), agents (Phase 5), admin REST/WS (Phase 6), real frontends (Phase 7), demo polish + Grafana (Phase 8)
- Upstream FE forks (OpenAI customer-support sample, TailAdmin) — happen in Phase 7
- Realistic demo seed, full LLM-mock implementation — Phase 8

</domain>

<decisions>
## Implementation Decisions

### Service Skeleton Depth

- **D-01:** At end of Phase 1, `make demo` produces 4 healthy stub containers (backend, crm, user-frontend, admin-frontend) plus Postgres + Redis healthy. Apps don't do real work yet — the demo walkthrough *shape* exists from day one, and Phase 3+ replaces stubs with real implementations.
- **D-02:** Python service stubs (backend + CRM) contain a minimal `app/main.py` = `FastAPI()` + `GET /health → {"ok": true}`, plus `pyproject.toml`, `Dockerfile`, `README.md`. **No** pydantic-settings, structlog, or `/metrics` in Phase 1 — those land in Phase 3 (BEND-04, BEND-05, BEND-08). Phase 1 establishes *conventions*, not application code.
- **D-03:** Frontend stubs are blank Vite shells per FE: React 19 + TS + Tailwind, single placeholder page (e.g. "AgentKit — User" / "AgentKit — Admin"). Tailwind **3.4** for `services/user-frontend/`, Tailwind **4** for `services/admin-frontend/` — version pins are calcified now per Pitfall #24. The actual upstream forks (OpenAI `customer-support` ChatKit sample, TailAdmin free) happen in Phase 7 (UFE-01, AFE-01).
- **D-04:** Each service ships its production-shape multi-stage `Dockerfile` from Phase 1: Python services use `python:3.13-slim-bookworm` + `uv` multi-stage (builder → runtime); FE services use `node:22-alpine` build stage piped into `nginx:1.27-alpine` runtime. Phase 8 only tunes (BuildKit cache mounts, healthchecks, image-size pass) — the *shape* is final in Phase 1.
- **D-05:** Compose split = `docker-compose.yml` (production-shape: built images, no mounts) + `docker-compose.override.yml` (dev: bind mounts + hot-reload commands; loaded automatically by `make dev`). `make demo` uses base only (`docker compose -f docker-compose.yml ...`). A separate `docker-compose.demo.yml` is added in Phase 8 only if demo-specific config diverges from base.

### Makefile Target Catalog & Namespacing

- **D-06:** Phase 1 ships ~18–20 root-level Make targets covering the full dev/ops lifecycle:
  - **Lifecycle:** `help, demo, dev, up, down, build, logs, ps, clean, fresh`
  - **Quality:** `lint, fmt, test, test-unit, test-integration, e2e`
  - **Data:** `migrate, seed`
  - Targets whose *behavior* lands in a later phase (`migrate`, `seed`, `e2e`, `test-integration`) print `"[Phase 1] Placeholder — implementation lands in Phase X"` and exit 0. The Make *surface* is established once in Phase 1; later phases fill in behavior without changing target names.
- **D-07:** Per-service Make targets follow `<action>-<service>` hyphenated naming (e.g. `test-backend`, `lint-admin-frontend`, `migrate-crm`, `dev-user-frontend`). Reads as "run *action* on *service*". Tab-completion groups by action. **Not** dotted (`backend.test`) and **not** env-var (`make test SERVICE=backend`).
- **D-08:** Root Makefile delegates to per-service commands via `docker compose exec <svc> <cmd>` (e.g. `make test-backend` ≈ `docker compose exec backend uv run pytest`). **The container is the canonical execution environment.** This honors FOUND-08 ("Docker required, nothing else installed globally"). Per-service `Makefile`s do **not** exist (per ARCHITECTURE.md §"Directory rationale") — the root Makefile is the only Makefile.
- **D-09:** Branch policy + worktree conventions live in **`docs/branching.md`** (or equivalent doc), not in Make targets. Convention: trunk-based on `main`; phase work uses the GSD worktree tooling (`/gsd:workspace`, `/gsd:workstreams`); one PR per plan. The Makefile itself is **worktree-agnostic** — no `worktree.*` / `wt-*` targets that wrap GSD; targets work correctly from any worktree (no hardcoded paths, no global state). The "wired into the Makefile" language in Phase 1 SC5 is satisfied by `make demo` / `make dev` working cleanly from any worktree, *not* by re-implementing GSD's worktree commands as Makefile wrappers.

### Claude's Discretion

The user did not select the four lower-priority gray areas. Researcher/planner pick the concrete tooling, grounded in prior decisions and the PITFALLS list:

- **D-10 (delegated):** **Pre-commit secret scanner.** Pick the lowest-friction tool that catches the patterns FOUND-05 cares about (OpenAI `sk-…`, Stripe `sk_live_…` / `pk_live_…`, AWS `AKIA…`, GitHub `ghp_…`, generic high-entropy strings). Recommended starting point: `gitleaks` via `pre-commit-hooks` repo, or `detect-secrets` if a baseline file is preferred. Whichever, the hook must be wired in `.pre-commit-config.yaml` and a tiny test fixture (a deliberately leaked fake key) must demonstrate the hook fires.
- **D-11 (delegated):** **`Runner.run_sync` ban implementation.** First try Ruff's `flake8-tidy-imports` `banned-api` config; fall back to a grep-based pre-commit hook (`grep -nE "Runner\.run_sync\(" services/` exits non-zero) if Ruff can't enforce method-call bans. Ship a deliberately-violating test fixture proving the rule fires (and gets removed before commit). Anticipates Phase 5; the lint guardrail must exist in Phase 1 even though no `Runner.run_sync` will appear until Phase 5 (Pitfall #6).
- **D-12 (delegated):** **`org_id` convention documentation form.** ROADMAP says "project skill / ADR" — pick **ADR** (`docs/adr/0001-org-id-convention.md`). Survives commercial forks better than `.claude/skills/`-only docs (forks may not even use Claude). The ADR documents: column shape (`org_id: Mapped[uuid.UUID]` with `Index`), the single-tenant default value, why it exists, and the migration pattern for layering multi-tenancy in a fork (Pitfall #13). A short Claude project skill referencing the ADR is welcome but not required.
- **D-13 (delegated):** **`FORK_CHECKLIST.md` skeleton structure.** Section per change a commercial fork must make:
  1. *Replace dummy CRM* — delete `services/crm/`, point `function_tool` definitions in `services/backend/app/agents/tools/` at the real client API
  2. *Rotate secrets* — `JWT_SECRET`, `CHATKIT_DOMAIN_KEY`, seeded admin password, OpenAI API key
  3. *Wipe demo data* — drop seeded conversations, demo products, demo admin user
  4. *Adjust posture* — multi-tenancy if needed (the `org_id` ADR explains the migration), real user auth on user FE if needed (replaces the name-only screen)
  5. *Re-fork or pin frontends* — decide whether to keep TailAdmin styling or replace it, whether to keep ChatKit `customer-support` shape or trim further
  Phase 1 ships the *skeleton* with placeholders / TODOs; Phase 8 (POL-05) finalizes the content alongside `docs/DEMO.md`.
- **D-14 (delegated):** **Layered LLM-mocking strategy doc.** Phase 1 ships `docs/testing/llm-mocking.md` (or an ADR — researcher's pick) documenting the three layers per Pitfall #19: (1) unit-test mocks of the OpenAI client, (2) recorded cassettes with redaction for integration runs, (3) manual smoke against the real API. Concrete implementation (`make test` running fully offline; cassette tooling) lands in Phase 8 (TEST-05). Phase 1 only locks the *strategy*.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project-level (must-read)
- `.planning/PROJECT.md` — Locked stack, key decisions, conventions, out-of-scope
- `.planning/REQUIREMENTS.md` — Phase 1 maps to: **FOUND-01, FOUND-02, FOUND-04, FOUND-05, FOUND-06, FOUND-07, FOUND-08** (FOUND-03 is Phase 8)
- `.planning/ROADMAP.md` §"Phase 1: Foundation & Build Harness" — Goal, success criteria (5), guardrails referencing PITFALLS #6, #13, #14, #19, #21, #22
- `CLAUDE.md` — Convention summary; the "Conventions" section is authoritative

### Stack & architecture (must-read for planner)
- `.planning/research/STACK.md` — Pinned versions: Python 3.13, FastAPI 0.136, SQLAlchemy 2.0.49, asyncpg 0.31, Alembic 1.18, `uv`, `python:3.13-slim-bookworm`, `node:22-alpine`, `nginx:1.27-alpine`, Tailwind 3.4 (user) and 4 (admin). **Phase 1 honors these pins.** §"Containerisation" has the canonical Dockerfile templates and the no-`version:`-key Compose pattern.
- `.planning/research/ARCHITECTURE.md` §2 "Monorepo Layout" — Authoritative directory tree (every dir Phase 1 must produce). §"Shared linting / formatting" — per-service identical-but-duplicated Ruff/mypy/ESLint/Prettier configs (NOT a single root config). §3.x informs Phase 3+ but the layout is Phase 1 work.
- `.planning/research/PITFALLS.md` — Phase 1 must mitigate:
  - **#6** `Runner.run_sync` deadlock under FastAPI — lint rule lives in Phase 1 (anticipates Phase 5)
  - **#13** Seeded-admin / single-tenant lock-in — `org_id` ADR captured in Phase 1
  - **#14** CRM coupled into backend — directory layout enforces isolation; `services/crm/` is its own service from day one
  - **#19** Test posture / LLM-mocking — strategy doc in Phase 1; implementation in Phase 8
  - **#21** `.env` sprawl — single root `.env.example`, secret-scan pre-commit hook
  - **#22** Makefile-as-orchestrator — root Makefile is thin, every target `.PHONY`, `make help` mandatory
  - **#24** Tailwind v3 vs v4 mix — major versions pinned per FE in Phase 1
- `.planning/research/SUMMARY.md` — Cross-cutting research synthesis
- `.planning/research/FEATURES.md` — Feature matrix (informs FORK_CHECKLIST scope coverage)

### Reference material (read-only — do not modify)
- `PROJECT_KICKOFF.md` (repo root) — Original kickoff brief; source of "Don't wrap ChatKit/Agents primitives" and the demo-vs-fork dual mandate
- `api_products_maslotom.py` (repo root) — Reference parser informing the dummy CRM data shape (used in Phase 2). Phase 1 keeps it untouched at repo root.

### Locked decisions (carrying forward — do NOT re-litigate during planning)
- Monorepo with `services/{backend,crm,user-frontend,admin-frontend}/` (PROJECT.md, FOUND-01)
- Root `Makefile` is the only Makefile; every target `.PHONY` (CLAUDE.md, ARCHITECTURE.md §2)
- Single root `.env.example` documents every variable; pydantic-settings is the read mechanism but full Settings models live in Phase 3 (FOUND-04, ARCHITECTURE.md §2)
- Per-service `pyproject.toml` / `package.json` with identical-but-duplicated lint configs (ARCHITECTURE.md §"Shared linting / formatting")
- `org_id` on every persistence model from day one — captured as an ADR in Phase 1, applied starting Phase 3 (CLAUDE.md, FOUND-06)
- argon2-cffi (NOT passlib), PyJWT (NOT python-jose), `uv` for Python (CLAUDE.md, STACK.md "What NOT to Use")
- No CI in v1 — pre-commit hooks only (FOUND-05, project Conventions)
- Image shapes: `python:3.13-slim-bookworm` + `uv` multi-stage / `node:22-alpine` build → `nginx:1.27-alpine` runtime (STACK.md §Containerisation)
- Tailwind 3.4 (user FE) and Tailwind 4 (admin FE) version-pinned per FE — anti-Pitfall #24

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- **`api_products_maslotom.py`** (repo root) — reference parser; not run by Phase 1, but its presence sets the precedent that "monorepo includes external reference material at root level for later phases to consume." Stays untouched. CRM design (Phase 2) reads its row shape.
- **`.planning/research/STACK.md` §Backend Dockerfile / §Frontend Dockerfile / §docker-compose.yml** — concrete Dockerfile and Compose templates the planner should adapt directly, not invent from scratch.
- **`.planning/research/ARCHITECTURE.md` §2 monorepo tree** — full directory layout; Phase 1 *produces* this exact tree (minus application code, which lands in later phases).

### Established Patterns
- **GSD planning lives under `.planning/`** — Phase 1 must NOT modify any `.planning/` file (those are GSD-managed). It produces only: `services/{backend,crm,user-frontend,admin-frontend}/`, `infra/`, `scripts/`, `docs/`, root config files (`Makefile`, `docker-compose.yml`, `docker-compose.override.yml`, `.env.example`, `.pre-commit-config.yaml`, `.editorconfig`, `.gitignore`), and per-service config files (`pyproject.toml`, `package.json`, `Dockerfile`, `README.md`).
- **Per-service self-containment** — per ARCHITECTURE.md, identical-but-duplicated Ruff/mypy/Prettier/ESLint configs per service, *not* a root config. Forking a service is `cp -R services/<svc> <client>/` without picking up root-level lint state.
- **No top-level `packages/shared/`** — TS types between Python backend and frontends are hand-written per FE (ARCHITECTURE.md §2 rationale). Phase 1 must NOT introduce a shared types package.

### Integration Points
- **Container as canonical execution environment** — every per-service Make target executes via `docker compose exec`; Phase 1 must ensure `make dev` / `make up` boots all containers in a state where `exec` works (long-running entrypoint, *not* `exit 0`). Healthcheck stubs satisfy this.
- **Pre-commit framework integration** — single root `.pre-commit-config.yaml` invokes per-service tools via `language: system` + `entry:` patterns that `cd` into each service before running (since per-service configs are duplicated). The Python pre-commit framework (`pre-commit` package) is the canonical runner.
- **`make help` auto-generation pattern** — convention: each target's docstring lives in a `## ` comment above the target line; a `help` target greps them out. Standard Makefile help pattern; survives every fork.

</code_context>

<specifics>
## Specific Ideas

- The user explicitly **preferred hyphenated `<action>-<service>` Make-target naming** (`test-backend`) over the recommended dotted `<service>.<action>`. Honor this exactly — readers will type `test-backend`, not `backend.test`. Apply consistently across every per-service target produced in Phase 1 and beyond.
- The user accepted **real production-shape multi-stage Dockerfiles in Phase 1** — the dev/prod image split is calcified now, not deferred to Phase 8.
- The user chose to keep upstream forks (OpenAI `customer-support` sample, TailAdmin) in Phase 7 — Phase 1 does **NOT** pre-fork. **Blank Vite shells only** for the FE skeletons.
- The user picked the documented-branching path — the Makefile is **worktree-agnostic**. Do **not** add `worktree.*` Make targets that wrap GSD.
- "Healthy stubs" was the chosen Phase 1 demo experience — `make demo` from a clean clone shows 4 green service containers + Postgres + Redis healthy; it is not a "Not yet" notice and it is not just inert containers.

</specifics>

<deferred>
## Deferred Ideas

### From this discussion
*None new — discussion stayed strictly inside Phase 1 boundary.*

### Implicit deferrals (already mapped in ROADMAP.md)
- Upstream FE forks (OpenAI `customer-support` ChatKit sample, TailAdmin free) → **Phase 7** (UFE-01, AFE-01)
- pydantic-settings full Settings model + structlog + `/metrics` exporter → **Phase 3** (BEND-04, BEND-05, BEND-08)
- Demo-grade Compose tuning (BuildKit cache mounts, healthcheck commands, image-size pass, optional `docker-compose.demo.yml`) → **Phase 8** (DEPL-01, DEPL-02)
- Realistic demo seed (50+ conversations across 30 days, faker data) → **Phase 8** (POL-01, POL-02)
- Layered LLM-mocking *implementation* (cassette tooling, fully offline `make test`) → **Phase 8** (TEST-05). Phase 1 ships only the *strategy doc*.
- Grafana provisioning, Prometheus scrape config → **Phase 8** (TOOL-01, TOOL-02)

</deferred>

---

*Phase: 01-foundation-build-harness*
*Context gathered: 2026-05-02*
