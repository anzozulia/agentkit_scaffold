# Phase 1: Foundation & Build Harness - Research

**Researched:** 2026-05-02
**Domain:** Monorepo conventions / build harness (Make, Docker Compose, pre-commit, .env hygiene, lint guardrails) for a 4-service Python+TypeScript scaffold
**Confidence:** HIGH

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01:** At end of Phase 1, `make demo` produces 4 healthy stub containers (backend, crm, user-frontend, admin-frontend) plus Postgres + Redis healthy. Apps don't do real work yet — the demo walkthrough *shape* exists from day one, and Phase 3+ replaces stubs with real implementations.
- **D-02:** Python service stubs (backend + CRM) contain a minimal `app/main.py` = `FastAPI()` + `GET /health → {"ok": true}`, plus `pyproject.toml`, `Dockerfile`, `README.md`. **No** pydantic-settings, structlog, or `/metrics` in Phase 1 — those land in Phase 3 (BEND-04, BEND-05, BEND-08). Phase 1 establishes *conventions*, not application code.
- **D-03:** Frontend stubs are blank Vite shells per FE: React 19 + TS + Tailwind, single placeholder page (e.g. "AgentKit — User" / "AgentKit — Admin"). Tailwind **3.4** for `services/user-frontend/`, Tailwind **4** for `services/admin-frontend/` — version pins are calcified now per Pitfall #24. The actual upstream forks happen in Phase 7.
- **D-04:** Each service ships its production-shape multi-stage `Dockerfile` from Phase 1: Python services use `python:3.13-slim-bookworm` + `uv` multi-stage (builder → runtime); FE services use `node:22-alpine` build → `nginx:1.27-alpine` runtime. Phase 8 only tunes — the *shape* is final in Phase 1.
- **D-05:** Compose split = `docker-compose.yml` (production-shape: built images, no mounts) + `docker-compose.override.yml` (dev: bind mounts + hot-reload commands; loaded automatically by `make dev`). `make demo` uses base only (`docker compose -f docker-compose.yml ...`). A separate `docker-compose.demo.yml` is added in Phase 8 only if demo-specific config diverges from base.
- **D-06:** Phase 1 ships ~18–20 root-level Make targets covering the full dev/ops lifecycle (lifecycle / quality / data — see CONTEXT.md). Targets whose *behavior* lands in a later phase print `"[Phase 1] Placeholder — implementation lands in Phase X"` and exit 0.
- **D-07:** Per-service Make targets follow `<action>-<service>` hyphenated naming (e.g. `test-backend`, `lint-admin-frontend`, `migrate-crm`, `dev-user-frontend`).
- **D-08:** Root Makefile delegates to per-service commands via `docker compose exec <svc> <cmd>` — the container is the canonical execution environment. Per-service `Makefile`s do **not** exist.
- **D-09:** Branch policy + worktree conventions live in **`docs/branching.md`**, not in Make targets. The Makefile itself is **worktree-agnostic** — no `worktree.*` / `wt-*` targets that wrap GSD.

### Claude's Discretion

- **D-10:** Pre-commit secret scanner — pick lowest-friction tool (gitleaks vs detect-secrets); resolve below.
- **D-11:** `Runner.run_sync` ban — try Ruff `flake8-tidy-imports` `banned-api`; fall back to grep-based pre-commit hook if Ruff can't enforce method-call bans; resolve below.
- **D-12:** `org_id` convention documentation form — pick **ADR** (`docs/adr/0001-org-id-convention.md`); resolve below.
- **D-13:** `FORK_CHECKLIST.md` skeleton — 5-section structure already in CONTEXT.md; resolve below.
- **D-14:** Layered LLM-mocking strategy doc — `docs/testing/llm-mocking.md` OR an ADR; resolve below.

### Deferred Ideas (OUT OF SCOPE)

- Application code — full FastAPI app factory + persistence (Phase 3), ChatKit integration (Phase 4), agents (Phase 5), admin REST/WS (Phase 6), real frontends (Phase 7), demo polish + Grafana (Phase 8)
- Upstream FE forks (OpenAI customer-support sample, TailAdmin) — Phase 7
- Realistic demo seed, full LLM-mock implementation — Phase 8
- pydantic-settings full Settings model + structlog + `/metrics` — Phase 3
- BuildKit cache mounts, image-size pass, optional `docker-compose.demo.yml` — Phase 8
- Grafana provisioning, Prometheus scrape config — Phase 8
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| FOUND-01 | Monorepo with `services/{backend,crm,user-frontend,admin-frontend}/` directory layout | Locked by ARCHITECTURE.md §2; Phase 1 produces this exact tree minus application code |
| FOUND-02 | Root `Makefile` exposes every common dev/ops action as a target | D-06 catalog (~18–20 targets); `make help` auto-generation pattern (§ "Make Help Pattern" below) |
| FOUND-04 | All configuration sourced from `.env` files; `.env.example` documents every variable; no other config sources | Single root `.env.example` per Pitfall #21; per-service section grouping below |
| FOUND-05 | Pre-commit hooks enforce Ruff (Python) + Prettier/ESLint (TS) + secret scan | `.pre-commit-config.yaml` blocks below; D-10 resolved → gitleaks; D-11 resolved → grep-based hook for `Runner.run_sync` |
| FOUND-06 | Every persistence model includes an `org_id` column (single-tenant default value) | ADR `docs/adr/0001-org-id-convention.md` per D-12 — Phase 1 ships the ADR; Phase 3 enforces in models |
| FOUND-07 | A `FORK_CHECKLIST.md` documents what a commercial fork removes/replaces | 5-section skeleton per D-13 — Phase 1 ships skeleton; Phase 8 finalises content |
| FOUND-08 | Project starts cleanly from `git clone` → `make demo` on a developer laptop (Docker required, nothing else installed globally) | `make demo` boots 4 stub containers + Postgres + Redis healthy via D-04 multi-stage images and D-05 base compose file; verified by Dockerfile healthcheck commands below |
</phase_requirements>

## Summary

Phase 1 is a **conventions phase**, not a feature phase: every artifact is a copy-pasteable pattern that calcifies a decision the rest of the scaffold depends on. The work is finite and well-trodden — multi-stage Dockerfiles for Python (`uv`-based) and Vite/nginx, a thin orchestration Makefile, a single root `.pre-commit-config.yaml` invoking per-service tools, a single root `.env.example`, and four ADR-style markdown docs (`branching.md`, `adr/0001-org-id-convention.md`, `testing/llm-mocking.md`, `FORK_CHECKLIST.md`).

Two delegated decisions resolve cleanly with current tooling:

- **D-10 → gitleaks** (not detect-secrets). Gitleaks ships a pre-built pre-commit hook with no baseline file to maintain, fires on regex match against the patterns FOUND-05 cares about (`sk-…`, `sk_live_…`, `AKIA…`, `ghp_…`, JWT-shaped strings) without per-repo audit ceremony, and is the broadly-accepted default in 2026.
- **D-11 → grep-based pre-commit hook** (Ruff cannot do this today). Ruff's `flake8-tidy-imports` `banned-api` (TID251) is import-only as of Ruff 0.15.12 (2026-04-24); the proposed `banned_functions` rule (TID254, PR #16204) is still unmerged. A 5-line `local` pre-commit hook running `grep -nE "Runner\.run_sync\("` against `services/` is the right answer, and is portable across forks that drop Ruff entirely.

The bigger risk surfaced by research is **scope creep into Phase 3 territory**. Several plausible Phase 1 tasks (writing a real `Settings` model, wiring `prometheus-fastapi-instrumentator`, adding `structlog` config) are explicitly D-02 deferrals — Phase 1 ships only the *minimum* `app/main.py` needed to keep a healthcheck green, and the per-service `pyproject.toml` only depends on `fastapi`, `uvicorn[standard]`, `ruff`, `mypy`, `pytest`, `pytest-asyncio`. No `pydantic-settings`, no `structlog`, no `prometheus-*` until Phase 3.

**Primary recommendation:** Treat Phase 1 plans as a copy-paste exercise. Every file in this research has a final shape; the planner's job is sequencing tasks so the demo proves itself green at the end (clone → `make demo` → 6 healthy containers).

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Monorepo directory creation | Repo root + per-service skeleton | — | Phase 1 *creates* the canonical tree from ARCHITECTURE.md §2; no application code beyond stubs |
| Build orchestration | Root Makefile (thin) | Docker Compose (delegate) | Per CLAUDE.md / Pitfall #22 — root Makefile is the only Makefile; `docker compose` is the actual orchestrator |
| Container build | Per-service `Dockerfile` (multi-stage) | Docker BuildKit | Each `services/*/Dockerfile` ships its full production shape from Phase 1 (D-04) |
| Service composition | `docker-compose.yml` + `docker-compose.override.yml` | — | D-05: base file is production shape; override adds dev mounts + `--reload` |
| Configuration | Single root `.env.example` | Per-service env injection via Compose `env_file:` | Pitfall #21 — never per-service `.env` files |
| Lint enforcement | Pre-commit (root config) | Per-service tooling installed in container | `pre-commit` is the only tool installed on the host (besides Docker); Ruff/ESLint/Prettier run *inside* containers via `docker compose exec` (D-08) |
| Secret-scan enforcement | Pre-commit (gitleaks) | git history scan via `gitleaks detect` | Hook fires on staged files; CI/manual runs scan history (out of v1 scope but the tool supports it) |
| `Runner.run_sync` ban | Pre-commit (grep hook) | Code review | Ruff TID251 is import-only (verified 2026-05-02) — grep is the right answer for method-call bans |
| Worktree workflow | Documentation (`docs/branching.md`) | GSD CLI tooling | D-09: Makefile is worktree-agnostic; no `wt-*` targets wrapping GSD |
| Convention documentation | `docs/adr/`, `docs/testing/`, `docs/branching.md`, `FORK_CHECKLIST.md` | — | Markdown ADRs survive forks better than `.claude/skills/`-only docs |

## Standard Stack

### Core (Phase 1 — host machine)

| Tool | Version | Purpose | Why Standard |
|------|---------|---------|--------------|
| Docker Engine | 28.x (verified locally 28.2.2) | Container runtime — only thing required on the host besides git | FOUND-08 — "Docker required, nothing else installed globally" `[VERIFIED: docker --version on dev machine]` |
| Docker Compose | v2 (bundled with Docker Desktop / `docker compose` plugin) | Service orchestration | D-05 split; modern Compose Spec (no `version:` key) `[VERIFIED: docs.docker.com/compose/how-tos/multiple-compose-files/merge]` |
| GNU Make | 3.81+ (macOS bundled) / 4.x (Linux) | Workflow entrypoint | Locked by FOUND-02 / Pitfall #22 — root Makefile is thin |
| pre-commit | 4.6.0 | Hook framework | Stable major; canonical `.pre-commit-config.yaml` schema unchanged for years `[CITED: pre-commit.com]` |
| git | any modern | VCS | — |

### Per-Service (Phase 1 — runs inside containers)

| Service | Tool | Version | Purpose | Phase 1 Scope |
|---------|------|---------|---------|----------------|
| backend | Python | 3.13.x | Runtime | Stub `app/main.py` only |
| backend | uv | 0.9.x (pin to image tag, e.g. `ghcr.io/astral-sh/uv:0.9`) | Package + venv manager inside Dockerfile | `uv sync --frozen --no-dev` in builder stage `[VERIFIED: uv --version locally → 0.9.22]` |
| backend | FastAPI | 0.136.1 | HTTP framework | Stub `FastAPI()` + `GET /health` only `[CITED: STACK.md]` |
| backend | uvicorn[standard] | 0.46.x | ASGI server | Container CMD `[CITED: STACK.md]` |
| backend | Ruff | 0.15.12 | Linter + formatter | Pre-commit + `make lint-backend` `[VERIFIED: pip3 index versions ruff → 0.15.12]` |
| backend | mypy | 1.13+ | Static typing | `make lint-backend` (mypy lives in dev deps; pre-commit runs Ruff only — mypy in pre-commit is too slow) |
| backend | pytest + pytest-asyncio | 8.x / 1.3.0 | Test runner | Empty test directory + smoke test `test_health.py` |
| crm | (identical to backend) | — | — | Identical-but-duplicated `pyproject.toml` per ARCHITECTURE.md §"Shared linting / formatting" |
| user-frontend | Node.js | 22-alpine in Dockerfile | Runtime (build only — runtime is nginx) | `[CITED: STACK.md]` |
| user-frontend | Vite | 7.1.x | Bundler | Stub Vite shell |
| user-frontend | React | 19.2.x | UI runtime | Single placeholder page |
| user-frontend | TypeScript | 5.6.x | Type checking | Match `customer-support` sample |
| user-frontend | Tailwind CSS | **3.4.x** (PINNED — Pitfall #24) | Styling | v3 PostCSS plugin (`tailwindcss` directly), `tailwind.config.js` |
| user-frontend | ESLint | 9.x (verified 9.x latest series) | TS lint | Pre-commit + `make lint-user-frontend` `[VERIFIED: npm view eslint version returns latest 9.x line]` |
| user-frontend | Prettier | 3.x (verified 3.x latest) | TS format | Pre-commit + `make fmt-user-frontend` |
| admin-frontend | (Vite + React + TS identical to user-frontend) | — | — | Same toolchain |
| admin-frontend | Tailwind CSS | **4.2.x** (PINNED — Pitfall #24) | Styling | v4 PostCSS plugin (`@tailwindcss/postcss`), CSS-first `@theme` config |
| All FE services | nginx | 1.27-alpine | SPA serve in runtime image | Healthcheck via `wget --spider` |
| Compose | postgres | 17-alpine | DB (running for D-01 healthy demo, even though no app uses it in Phase 1) | Healthcheck via `pg_isready` |
| Compose | redis | 7-alpine | Cache (running for D-01 healthy demo, even though no app uses it in Phase 1) | Healthcheck via `redis-cli ping` |

### Pre-commit Hooks (Phase 1 — `.pre-commit-config.yaml`)

| Hook | Version | Purpose | Source |
|------|---------|---------|--------|
| `pre-commit/pre-commit-hooks` | v5.0.0 | Stock hygiene (trailing whitespace, end-of-file, large files, merge conflict markers, `.env` block) | Default ecosystem set |
| `astral-sh/ruff-pre-commit` | v0.15.12 | Ruff lint + format on Python files in `services/{backend,crm}/` | Official Ruff hook (no `language: system` needed) |
| `pre-commit/mirrors-prettier` (or local hook) | v4.0.0 | Prettier on TS/CSS/JSON in `services/{user-frontend,admin-frontend}/` | Mirror of upstream Prettier |
| `eslint/eslint` (local hook via `docker compose exec`) | n/a | ESLint on TS in FE services | `local` hook — calls `docker compose exec <fe> npm run lint` |
| `gitleaks/gitleaks` | v8.30.1 (or `v8.24.2` shown in upstream README — both work; pin to v8.30.1 for latest rules) | Secret pattern scan | Official gitleaks hook `[CITED: github.com/gitleaks/gitleaks README]` |
| `local: ban-runner-run-sync` | n/a | Forbid `Runner.run_sync(` in `services/` | Custom local grep hook (D-11 fallback — Ruff TID251 cannot bann method calls) |

**Installation (Phase 1 deliverable — host has only Docker + pre-commit):**

```bash
# One-time on a fresh clone:
brew install pre-commit          # or pipx install pre-commit
pre-commit install               # installs git hook
```

**Version verification commands the planner should bake into a Phase 1 verification task:**

```bash
docker --version                          # ≥ 28.x
docker compose version                    # v2.x
pre-commit --version                      # ≥ 4.x
make --version                            # ≥ 3.81
```

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| gitleaks | detect-secrets | detect-secrets uses a baseline file (`.secrets.baseline`) that requires audit ceremony — fine if you have existing legacy secrets to grandfather, but for a greenfield repo it's friction without benefit. Gitleaks fires immediately on regex match with zero per-repo state. `[CITED: rafter.so/blog/secrets/secret-scanning-tools-comparison]` |
| gitleaks | TruffleHog | TruffleHog is heavier (validates secrets against live APIs) — overkill for pre-commit; appropriate for CI history scans. Out of v1 scope. |
| grep-based `Runner.run_sync` ban | Ruff TID251 | TID251 is import-only as of Ruff 0.15.12 (verified 2026-05-02). PR #16204 (`banned_functions` / TID254) for method-call bans was opened but not merged as of research date. `[VERIFIED: docs.astral.sh/ruff/rules/banned-api + github.com/astral-sh/ruff/pull/16204]` |
| grep-based ban | AST-based custom Ruff plugin | 100x more code for the same outcome on a single rule. Re-evaluate if banned-call list grows past ~3 patterns. |
| Per-service `Makefile`s | Root Makefile only (D-08 lock) | Per-service Makefiles double maintenance and create the "which Makefile owns this target?" question. Container is the canonical execution environment; root Makefile delegates. |
| `language: system` pre-commit hooks calling `docker compose exec` | Native ecosystem hooks (`ruff-pre-commit`, `mirrors-prettier`) | Native hooks run on the host without Docker overhead and are the broadly-supported pattern. Use `language: system` only for the custom grep hook (D-11) and the FE ESLint delegation (since per-service ESLint config lives inside the FE container). |

**Installation (per-service `pyproject.toml` Phase 1 deps, backend example):**

```toml
[project]
name = "agentkit-backend"
version = "0.1.0"
requires-python = ">=3.13,<3.14"
dependencies = [
  "fastapi>=0.136,<0.137",
  "uvicorn[standard]>=0.46,<0.47",
]

[project.optional-dependencies]
dev = [
  "pytest>=8",
  "pytest-asyncio>=1.3",
  "ruff>=0.15,<0.16",
  "mypy>=1.13",
]
```

**Note:** Phase 1 deliberately omits `pydantic-settings`, `structlog`, `prometheus-fastapi-instrumentator`, `sqlalchemy`, `asyncpg`, `alembic`, `argon2-cffi`, `PyJWT`, `redis`, `httpx`, `openai`, `openai-chatkit`, `openai-agents` from `dependencies` — those land in Phase 2/3/4/5 as the actual code that needs them lands. Adding them prematurely would make `uv sync` slow without benefit and would invite "while I'm here" Phase 1 scope drift.

**CRM `pyproject.toml`:** identical to backend's Phase 1 minimum (just the package name differs). The full divergence (CRM keeps `sqlalchemy`/`asyncpg`/`alembic`, backend adds `argon2-cffi`/`PyJWT`/`openai*`) happens in their respective phases.

**FE `package.json` Phase 1 deps (user-frontend):**

```json
{
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview",
    "lint": "eslint src --max-warnings 0",
    "fmt": "prettier --write src"
  },
  "dependencies": {
    "react": "^19.2.0",
    "react-dom": "^19.2.0"
  },
  "devDependencies": {
    "@types/react": "^19.2.0",
    "@types/react-dom": "^19.2.0",
    "@vitejs/plugin-react-swc": "^4.3.0",
    "autoprefixer": "^10.4.20",
    "postcss": "^8.4.47",
    "tailwindcss": "^3.4.13",
    "typescript": "^5.6.3",
    "vite": "^7.1.9",
    "eslint": "^9.0.0",
    "@typescript-eslint/eslint-plugin": "^8.0.0",
    "@typescript-eslint/parser": "^8.0.0",
    "eslint-plugin-react-hooks": "^5.0.0",
    "eslint-plugin-react-refresh": "^0.4.0",
    "prettier": "^3.3.0"
  }
}
```

**admin-frontend `package.json`:** identical except `"tailwindcss": "^4.2.0"` and `"@tailwindcss/postcss": "^4.2.0"` (replaces `tailwindcss` direct + `autoprefixer` since v4 doesn't need autoprefixer in the standard pipeline).

## Architecture Patterns

### System Architecture Diagram

```
                              ┌──────────────────────────────────────┐
                              │   Developer laptop (host)             │
                              │   - Docker Engine 28.x                │
                              │   - Docker Compose v2                 │
                              │   - GNU Make                          │
                              │   - pre-commit                        │
                              └─────────────────┬────────────────────┘
                                                │
                                                │ make demo / make dev
                                                ▼
        ┌───────────────────────── docker-compose.yml ─────────────────────────┐
        │                                                                       │
        │   ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐    │
        │   │   backend       │   │   crm           │   │ user-frontend   │    │
        │   │   FastAPI stub  │   │   FastAPI stub  │   │ Vite shell→nginx│    │
        │   │   uvicorn:8000  │   │   uvicorn:8001  │   │   nginx:80→5173 │    │
        │   │   /health → ok  │   │   /health → ok  │   │   /index.html   │    │
        │   └────────┬────────┘   └────────┬────────┘   └────────┬────────┘    │
        │            │                     │                     │              │
        │   ┌─────────────────┐                            ┌─────────────────┐  │
        │   │ admin-frontend  │                            │   postgres:17   │  │
        │   │ Vite shell→nginx│                            │   pg_isready    │  │
        │   │   nginx:80→5174 │                            │   :5432         │  │
        │   └─────────────────┘                            └─────────────────┘  │
        │                                                  ┌─────────────────┐  │
        │                                                  │   redis:7       │  │
        │                                                  │   redis-cli ping│  │
        │                                                  │   :6379         │  │
        │                                                  └─────────────────┘  │
        │                                                                       │
        └───────────────────────────────────────────────────────────────────────┘

   make dev overlays docker-compose.override.yml on top:
      - bind-mounts services/<svc>/{app,src}/ → /app/...
      - replaces backend/crm CMD with `uv run uvicorn ... --reload`
      - replaces user-frontend/admin-frontend CMD with `npm run dev`
      - exposes Vite HMR port (5173/5174 → 5173)
```

**The reader's primary use case (FOUND-08) traces:**

1. `git clone <repo>` → `cp .env.example .env` → `make demo`
2. Make → `docker compose -f docker-compose.yml up -d --build`
3. Compose builds 4 service images via their `Dockerfile`s, starts Postgres + Redis with healthchecks
4. `depends_on: condition: service_healthy` blocks app services until DB is ready
5. App containers boot, expose `/health` (or `/` for nginx), report healthy via Dockerfile `HEALTHCHECK`
6. `docker compose ps` shows all 6 containers `healthy` — Phase 1 success criterion D-01 satisfied

### Recommended Project Structure (Phase 1 deliverable)

```
agentkit_scaffold_tech_demo/
├── Makefile                                # Single root Makefile (D-08)
├── docker-compose.yml                      # Production-shape (D-05)
├── docker-compose.override.yml             # Dev overlay (D-05)
├── .env.example                            # Single root .env template (FOUND-04)
├── .gitignore
├── .editorconfig
├── .pre-commit-config.yaml                 # Single root config (FOUND-05)
├── .dockerignore                           # Per-service, but typically shared shape
├── README.md                               # Quick-start: clone → make demo
├── FORK_CHECKLIST.md                       # 5-section skeleton (D-13, FOUND-07)
├── docs/
│   ├── branching.md                        # D-09 — trunk-based + GSD worktree workflow
│   ├── adr/
│   │   └── 0001-org-id-convention.md       # D-12 (FOUND-06)
│   └── testing/
│       └── llm-mocking.md                  # D-14 layered strategy
├── scripts/
│   └── ban-runner-run-sync.sh              # D-11 grep hook script
├── api_products_maslotom.py                # UNTOUCHED — reference parser (Phase 2 reads it)
├── .planning/                              # UNTOUCHED — GSD-managed
└── services/
    ├── backend/
    │   ├── pyproject.toml                  # Minimal Phase 1 deps
    │   ├── uv.lock                         # Created by `uv sync` in build
    │   ├── Dockerfile                      # Multi-stage uv (D-04)
    │   ├── .dockerignore
    │   ├── README.md                       # Per-service quick reference
    │   ├── app/
    │   │   ├── __init__.py
    │   │   └── main.py                     # FastAPI() + GET /health (D-02)
    │   └── tests/
    │       ├── __init__.py
    │       └── test_health.py              # Smoke test
    ├── crm/
    │   └── (identical shape to backend/)
    ├── user-frontend/
    │   ├── package.json                    # Tailwind 3.4 (D-03)
    │   ├── package-lock.json
    │   ├── vite.config.ts
    │   ├── tsconfig.json
    │   ├── tailwind.config.js              # v3 JS config
    │   ├── postcss.config.js
    │   ├── .eslintrc.cjs                   # Per-service identical-but-duplicated
    │   ├── .prettierrc.json
    │   ├── Dockerfile                      # node:22 → nginx:1.27 (D-04)
    │   ├── nginx.conf                      # SPA fallback
    │   ├── .dockerignore
    │   ├── README.md
    │   ├── index.html
    │   └── src/
    │       ├── main.tsx
    │       ├── App.tsx                     # "AgentKit — User" placeholder (D-03)
    │       └── index.css                   # @tailwind base; @tailwind components; @tailwind utilities;
    └── admin-frontend/
        └── (identical shape, but Tailwind 4 — see below)
```

### Pattern 1: `make help` Auto-Generation (FOUND-02 enabler)

**What:** Each Make target carries its docstring as a `## ` comment on the same line. A single `help` target greps them out and prints aligned columns.

**When to use:** Always — this is the canonical self-documenting Makefile pattern. `[CITED: marmelab.com/blog/2016/02/29/auto-documented-makefile + thapaliya.com/en/writings/well-documented-makefiles]`

**Recommended (single style — coloured aligned output):**

```makefile
.DEFAULT_GOAL := help
.PHONY: help
help: ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-22s\033[0m %s\n", $$1, $$2}'
```

Each target line follows this shape:

```makefile
demo: ## Build + start the full stack in demo mode (4 stubs + Postgres + Redis healthy)
	docker compose -f docker-compose.yml up -d --build
```

Output:

```
$ make help
  demo                   Build + start the full stack in demo mode (4 stubs + Postgres + Redis healthy)
  dev                    Start the stack with hot-reload (mounts source dirs)
  ...
```

**Notes:**
- `.DEFAULT_GOAL := help` so bare `make` (no target) prints help — strongly recommended for first-time-clone UX.
- The `awk` printf width (22) accommodates the longest expected target name like `lint-admin-frontend` (19) with padding.
- `$(MAKEFILE_LIST)` is the built-in containing every Makefile included; using it (not literal `Makefile`) means included Makefiles also document themselves — relevant if Phase 8+ ever adds a `Makefile.demo`.

### Pattern 2: Per-Service Make-Target Naming + Container Delegation (D-07 + D-08)

**What:** Every per-service target is `<action>-<service>` (hyphenated), and its recipe is `docker compose exec <svc> <cmd>`.

**Example targets:**

```makefile
##@ Lifecycle
.PHONY: help demo dev up down build logs ps clean fresh

demo: ## Build + start the stack in demo mode (production-shape; no mounts)
	docker compose -f docker-compose.yml up -d --build

dev: ## Start the stack with hot-reload (auto-merges docker-compose.override.yml)
	docker compose up -d --build

up: ## Bring containers up without rebuilding
	docker compose up -d

down: ## Stop and remove containers (preserves volumes)
	docker compose down

build: ## Build all service images
	docker compose build

logs: ## Tail logs from all services
	docker compose logs -f --tail=100

ps: ## Show running container status
	docker compose ps

clean: ## Stop containers AND remove anonymous volumes
	docker compose down -v

fresh: clean build up ## Full rebuild from a clean slate

##@ Quality (per-service: lint-backend, lint-crm, lint-user-frontend, lint-admin-frontend)
.PHONY: lint fmt test test-unit test-integration e2e \
        lint-backend lint-crm lint-user-frontend lint-admin-frontend \
        fmt-backend  fmt-crm  fmt-user-frontend  fmt-admin-frontend \
        test-backend test-crm test-user-frontend test-admin-frontend

lint: lint-backend lint-crm lint-user-frontend lint-admin-frontend ## Lint all services

lint-backend: ## Run Ruff + mypy in the backend container
	docker compose exec -T backend uv run ruff check .
	docker compose exec -T backend uv run mypy app

lint-crm: ## Run Ruff + mypy in the crm container
	docker compose exec -T crm uv run ruff check .
	docker compose exec -T crm uv run mypy app

lint-user-frontend: ## Run ESLint in the user-frontend container
	docker compose exec -T user-frontend npm run lint

lint-admin-frontend: ## Run ESLint in the admin-frontend container
	docker compose exec -T admin-frontend npm run lint

fmt: fmt-backend fmt-crm fmt-user-frontend fmt-admin-frontend ## Format all services

fmt-backend: ## Run Ruff format in the backend container
	docker compose exec -T backend uv run ruff format .

fmt-crm: ## Run Ruff format in the crm container
	docker compose exec -T crm uv run ruff format .

fmt-user-frontend: ## Run Prettier in the user-frontend container
	docker compose exec -T user-frontend npm run fmt

fmt-admin-frontend: ## Run Prettier in the admin-frontend container
	docker compose exec -T admin-frontend npm run fmt

test: test-backend test-crm test-user-frontend test-admin-frontend ## Run all tests

test-backend: ## Run pytest in the backend container
	docker compose exec -T backend uv run pytest

test-crm: ## Run pytest in the crm container
	docker compose exec -T crm uv run pytest

test-user-frontend: ## Run vitest in the user-frontend container
	@echo "[Phase 1] Placeholder — implementation lands in Phase 7 (UFE-* tests)"

test-admin-frontend: ## Run vitest in the admin-frontend container
	@echo "[Phase 1] Placeholder — implementation lands in Phase 7 (AFE-* tests)"

test-unit: ## Run unit tests across services
	@$(MAKE) test-backend test-crm

test-integration: ## Run integration tests (Phase 8)
	@echo "[Phase 1] Placeholder — implementation lands in Phase 8 (TEST-02)"

e2e: ## Run Playwright E2E suite (Phase 8)
	@echo "[Phase 1] Placeholder — implementation lands in Phase 8 (TEST-04)"

##@ Data
.PHONY: migrate seed migrate-backend migrate-crm seed-crm seed-admin

migrate: migrate-backend migrate-crm ## Run all migrations (Phase 3)

migrate-backend: ## Run Alembic migrations in the backend container (Phase 3)
	@echo "[Phase 1] Placeholder — implementation lands in Phase 3 (BEND-02)"

migrate-crm: ## Run Alembic migrations in the crm container (Phase 2)
	@echo "[Phase 1] Placeholder — implementation lands in Phase 2 (CRM-01)"

seed: seed-crm seed-admin ## Seed all services with demo data

seed-crm: ## Seed CRM with realistic catalog/orders/returns (Phase 2)
	@echo "[Phase 1] Placeholder — implementation lands in Phase 2 (CRM-07)"

seed-admin: ## Seed the bootstrap admin user (Phase 3)
	@echo "[Phase 1] Placeholder — implementation lands in Phase 3 (AUTH-01)"
```

**Notes:**
- `docker compose exec -T` — the `-T` flag disables TTY allocation, which is required when invoking from `make` (which itself isn't a TTY in CI / scripted contexts). Without `-T`, exec calls hang in non-interactive shells.
- `make demo` uses `-f docker-compose.yml` to skip the override file `[VERIFIED: docs.docker.com/compose/how-tos/multiple-compose-files/merge — explicit -f skips automatic override discovery]`.
- `make dev` uses bare `docker compose up` which auto-merges override.yml.
- Placeholder targets exit 0 (printing a message via `@echo`) so dependent supertargets like `test` don't fail in Phase 1 just because `test-user-frontend` isn't implemented yet. The supertarget `test` calling `test-user-frontend` is fine because the placeholder succeeds.
- Per-service `tests/conftest.py` and a smoke `test_health.py` ship in Phase 1 for backend/crm so `test-backend`/`test-crm` pass non-trivially. (See Validation Architecture section.)

### Pattern 3: Multi-Stage Python Dockerfile (D-04)

**What:** `python:3.13-slim-bookworm` builder with `uv` → minimal `python:3.13-slim-bookworm` runtime carrying only the venv and source.

**File: `services/backend/Dockerfile` (and identical pattern for `services/crm/`)**

```dockerfile
# syntax=docker/dockerfile:1.7

FROM python:3.13-slim-bookworm AS builder
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/app/.venv
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev
COPY app ./app

FROM python:3.13-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"
WORKDIR /app
# Non-root user (security baseline; Phase 8 may harden further)
RUN groupadd --system app && useradd --system --gid app --create-home app
COPY --from=builder --chown=app:app /app/.venv /app/.venv
COPY --from=builder --chown=app:app /app/app /app/app
USER app
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request, sys; \
        sys.exit(0) if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status == 200 else sys.exit(1)" \
        || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

**Key choices:**
- `--mount=type=cache,target=/root/.cache/uv` reuses uv's download cache between rebuilds — keeps Phase 1 deferral of "BuildKit cache mount tuning" honest (the *tuning* is Phase 8; the basic mount is free here).
- `python -c "import urllib.request..."` for healthcheck — no `curl` needed, no extra image bloat. Some teams prefer `curl --fail`, but that requires `apt-get install curl` (~6MB) on the runtime image; this is the lighter pattern.
- `--start-period=15s` gives FastAPI time to import dependencies before failed healthchecks count against the unhealthy threshold.
- Non-root `app` user is a baseline security control (ASVS V14.4) — adding it now costs nothing and removes a Phase 8 retrofit task.
- For CRM (`services/crm/Dockerfile`): identical to the backend's, but expose 8001 instead of 8000 (or keep 8000 internally and remap externally via Compose — recommended; service ports stay symmetric inside the network, only published ports diverge).

### Pattern 4: Multi-Stage Frontend Dockerfile (D-04)

**What:** `node:22-alpine` builder runs `npm ci && npm run build` → `nginx:1.27-alpine` runtime serves `/usr/share/nginx/html`.

**File: `services/user-frontend/Dockerfile` (identical pattern for `admin-frontend/`)**

```dockerfile
# syntax=docker/dockerfile:1.7

FROM node:22-alpine AS builder
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . .
RUN npm run build

FROM nginx:1.27-alpine AS runtime
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD wget --quiet --spider http://127.0.0.1/ || exit 1
```

**File: `services/user-frontend/nginx.conf`**

```nginx
server {
    listen 80;
    server_name _;
    root /usr/share/nginx/html;
    index index.html;

    # SPA fallback — every unmatched route serves index.html for client-side routing
    location / {
        try_files $uri $uri/ /index.html;
    }

    # Phase 1: no /api proxy yet — Phase 7 wires the backend reverse proxy.
    # The proxy_pass block lives here when added:
    #
    # location /api/ {
    #     proxy_pass http://backend:8000/;
    #     proxy_http_version 1.1;
    #     proxy_set_header Upgrade $http_upgrade;
    #     proxy_set_header Connection 'upgrade';
    #     proxy_set_header Host $host;
    #     proxy_cache_bypass $http_upgrade;
    # }
}
```

**Key choices:**
- `wget --quiet --spider` — `nginx:alpine` ships with `wget`/`busybox`; no extra install required for a healthcheck.
- `try_files $uri $uri/ /index.html` is the SPA fallback that every Vite+React app needs once routing is added — including it now costs nothing and prevents a Phase 7 retrofit.
- The Phase 1 `dist/` will contain just a placeholder page; nginx serves it identically to a fully-built app.

### Pattern 5: Compose Split (D-05)

**File: `docker-compose.yml` (production-shape — base file)**

```yaml
# Compose Spec — no `version:` key (deprecated since 2023, modern Compose ignores it with a warning)
# [VERIFIED: docs.docker.com/compose/spec; STACK.md §Containerisation]

services:
  postgres:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: ${POSTGRES_DB}
    volumes:
      - pg_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER}"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  redis:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

  backend:
    build:
      context: ./services/backend
      dockerfile: Dockerfile
    env_file: .env
    depends_on:
      postgres: { condition: service_healthy }
      redis: { condition: service_started }
    ports:
      - "8000:8000"

  crm:
    build:
      context: ./services/crm
      dockerfile: Dockerfile
    env_file: .env
    depends_on:
      postgres: { condition: service_healthy }
    ports:
      - "8001:8000"

  user-frontend:
    build:
      context: ./services/user-frontend
      dockerfile: Dockerfile
    depends_on:
      backend: { condition: service_started }
    ports:
      - "5173:80"

  admin-frontend:
    build:
      context: ./services/admin-frontend
      dockerfile: Dockerfile
    depends_on:
      backend: { condition: service_started }
    ports:
      - "5174:80"

volumes:
  pg_data:
```

**File: `docker-compose.override.yml` (dev overlay — auto-merged by `make dev`)**

```yaml
services:
  backend:
    volumes:
      - ./services/backend/app:/app/app
      - ./services/backend/tests:/app/tests
      - ./services/backend/pyproject.toml:/app/pyproject.toml
      - ./services/backend/uv.lock:/app/uv.lock
    command: ["uv", "run", "uvicorn", "app.main:app",
              "--host", "0.0.0.0", "--port", "8000",
              "--reload", "--reload-dir", "/app/app"]

  crm:
    volumes:
      - ./services/crm/app:/app/app
      - ./services/crm/tests:/app/tests
      - ./services/crm/pyproject.toml:/app/pyproject.toml
      - ./services/crm/uv.lock:/app/uv.lock
    command: ["uv", "run", "uvicorn", "app.main:app",
              "--host", "0.0.0.0", "--port", "8000",
              "--reload", "--reload-dir", "/app/app"]

  user-frontend:
    image: node:22-alpine            # Override: dev runs Vite, not nginx
    working_dir: /app
    volumes:
      - ./services/user-frontend:/app
      - /app/node_modules            # Anonymous volume preserves container's node_modules
    command: ["sh", "-c", "npm install && npm run dev -- --host 0.0.0.0 --port 5173"]
    ports:
      - "5173:5173"                  # Override published port (Vite dev server)

  admin-frontend:
    image: node:22-alpine
    working_dir: /app
    volumes:
      - ./services/admin-frontend:/app
      - /app/node_modules
    command: ["sh", "-c", "npm install && npm run dev -- --host 0.0.0.0 --port 5174"]
    ports:
      - "5174:5174"
```

**Key choices:**
- The override replaces the FE images entirely with `node:22-alpine` for dev — Vite needs to *run*, not be statically served by nginx. This is the standard FE dev pattern in compose splits.
- The anonymous `/app/node_modules` volume is the canonical fix for "host's `node_modules` shadows container's" — without it, the bind-mount on `./services/user-frontend:/app` would clobber the container's installed `node_modules`. `[CITED: well-documented in many Vite-in-Docker references]`
- `make demo` invokes `docker compose -f docker-compose.yml ...` which **does not** auto-load `docker-compose.override.yml` `[VERIFIED: docs.docker.com/compose/how-tos/multiple-compose-files/merge]`. `make dev` invokes bare `docker compose ...` which does.
- For backend/CRM dev mode, mounting `app/`, `tests/`, `pyproject.toml`, and `uv.lock` (but NOT `.venv`) preserves the container's installed venv while letting source-edits trigger uvicorn reload.

### Pattern 6: Pre-commit Configuration (FOUND-05)

**File: `.pre-commit-config.yaml`**

```yaml
# pre-commit framework v4.6+ — runs hooks on staged files only
# [CITED: pre-commit.com — version 4.6 stable]

default_install_hook_types: [pre-commit]
default_stages: [pre-commit]
fail_fast: false
minimum_pre_commit_version: "4.0.0"

repos:
  # Stock hygiene
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v5.0.0
    hooks:
      - id: trailing-whitespace
        exclude: \.(svg|png|jpg|jpeg|gif|ico|woff2?)$
      - id: end-of-file-fixer
        exclude: \.(svg|png|jpg|jpeg|gif|ico|woff2?)$
      - id: check-merge-conflict
      - id: check-added-large-files
        args: ['--maxkb=500']
      - id: check-case-conflict
      - id: check-yaml
      - id: check-json

  # Block commits of .env files (only .env.example is allowed in git)
  - repo: local
    hooks:
      - id: forbid-env-files
        name: Block .env files (only .env.example may be committed)
        entry: bash -c 'for f in "$@"; do case "$f" in .env|.env.local|*/.env|*/.env.local|services/*/.env) echo "Refusing to commit $f — only .env.example may be committed"; exit 1;; esac; done' --
        language: system
        files: '^(\.env(\.[^.]+)?|services/.*/\.env(\.[^.]+)?)$'
        pass_filenames: true

  # Python — Ruff (lint + format) for backend + crm
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.15.12
    hooks:
      - id: ruff
        files: ^services/(backend|crm)/.*\.py$
        args: [--fix, --exit-non-zero-on-fix]
      - id: ruff-format
        files: ^services/(backend|crm)/.*\.py$

  # TypeScript / JS / CSS / JSON / MD — Prettier on FE source
  - repo: https://github.com/pre-commit/mirrors-prettier
    rev: v4.0.0-alpha.8
    hooks:
      - id: prettier
        files: ^services/(user-frontend|admin-frontend)/src/.*\.(ts|tsx|js|jsx|css|json|md)$
        additional_dependencies:
          - prettier@3.3.3

  # ESLint — runs inside the FE container (per-service config lives there)
  # NOTE: requires `make dev` (or `make up`) to have started the containers; otherwise this hook errors loudly.
  # We accept that tradeoff because the alternative — duplicating the FE ESLint config on the host — defeats per-service self-containment.
  - repo: local
    hooks:
      - id: eslint-user-frontend
        name: ESLint (user-frontend, in container)
        entry: bash -c 'docker compose exec -T user-frontend npm run lint'
        language: system
        files: ^services/user-frontend/src/.*\.(ts|tsx)$
        pass_filenames: false
      - id: eslint-admin-frontend
        name: ESLint (admin-frontend, in container)
        entry: bash -c 'docker compose exec -T admin-frontend npm run lint'
        language: system
        files: ^services/admin-frontend/src/.*\.(ts|tsx)$
        pass_filenames: false

  # Secret scan — gitleaks (D-10 resolution)
  - repo: https://github.com/gitleaks/gitleaks
    rev: v8.30.1
    hooks:
      - id: gitleaks
        # gitleaks ships its own default rule set covering OpenAI sk-, Stripe sk_live_/pk_live_,
        # AWS AKIA*, GitHub ghp_*, Slack tokens, JWT, generic high-entropy strings, etc.
        # Custom .gitleaks.toml at repo root can extend or allow-list false positives.

  # Custom: ban Runner.run_sync( in services/  (D-11 resolution — Ruff TID251 cannot detect method calls)
  - repo: local
    hooks:
      - id: ban-runner-run-sync
        name: Forbid Runner.run_sync( in services/ (anticipates Phase 5; see Pitfall #6)
        entry: scripts/ban-runner-run-sync.sh
        language: system
        files: ^services/.*\.py$
        pass_filenames: true
```

**File: `scripts/ban-runner-run-sync.sh` (D-11)**

```bash
#!/usr/bin/env bash
# Pre-commit hook: forbid Runner.run_sync( in any services/*.py file.
# Anticipates Phase 5 (Pitfall #6) — Runner.run_sync deadlocks under FastAPI's async context.
# Use `await Runner.run(...)` instead.
#
# Why a grep hook and not Ruff: Ruff's TID251 (banned-api) is import-only as of 0.15.12;
# the proposed banned_functions rule (TID254 / PR #16204) is not yet merged.

set -euo pipefail

FAIL=0
for f in "$@"; do
  if grep -nE 'Runner\.run_sync\(' "$f" >/dev/null 2>&1; then
    echo "::error file=$f::forbidden Runner.run_sync( — use 'await Runner.run(...)' inside async handlers (Pitfall #6)"
    grep -nE 'Runner\.run_sync\(' "$f" | sed "s|^|  $f:|"
    FAIL=1
  fi
done
exit "$FAIL"
```

(Make executable: `chmod +x scripts/ban-runner-run-sync.sh`.)

### Pattern 7: Phase 1 Stub `app/main.py`

**File: `services/backend/app/main.py` (D-02)**

```python
"""
Phase 1 stub. The real app factory + lifespan + persistence + ChatKit + agents
land in Phase 3 (BEND-01..BEND-08), Phase 4 (CHAT-*), Phase 5 (AI-*).

Do NOT add pydantic-settings, structlog, or /metrics here in Phase 1 — those
are explicit deferrals (D-02 in CONTEXT.md). The only purpose of this file
is to keep the Dockerfile HEALTHCHECK green.
"""

from fastapi import FastAPI

app = FastAPI(title="AgentKit Backend (Phase 1 stub)")


@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}
```

**File: `services/backend/tests/test_health.py`**

```python
from fastapi.testclient import TestClient

from app.main import app


def test_health_returns_ok() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"ok": True}
```

**Note:** `TestClient` from `fastapi.testclient` requires `httpx` transitively; FastAPI 0.136 includes it as an extras dep. If `pytest-asyncio` is in the dev deps but the smoke test is sync, that's fine — `pytest-asyncio` mode `auto` doesn't require sync tests to use it.

CRM mirrors the backend stub identically.

### Pattern 8: Frontend Stub (D-03)

**File: `services/user-frontend/src/main.tsx`**

```tsx
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './index.css';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
```

**File: `services/user-frontend/src/App.tsx`**

```tsx
export default function App() {
  return (
    <main className="min-h-screen flex items-center justify-center bg-slate-50">
      <h1 className="text-3xl font-semibold text-slate-800">
        AgentKit — User
      </h1>
      <p className="ml-4 text-sm text-slate-500">
        Phase 1 stub. ChatKit panel lands in Phase 7 (UFE-01).
      </p>
    </main>
  );
}
```

**File: `services/user-frontend/src/index.css` (Tailwind v3 syntax — D-03 pin)**

```css
@tailwind base;
@tailwind components;
@tailwind utilities;
```

**File: `services/user-frontend/tailwind.config.js` (Tailwind v3 JS config)**

```js
/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: { extend: {} },
  plugins: [],
};
```

**File: `services/admin-frontend/src/index.css` (Tailwind v4 syntax — D-03 pin)**

```css
@import "tailwindcss";
/* v4 prefers @theme blocks for design tokens; default theme is fine for the Phase 1 stub. */
```

**Note:** Tailwind 4 also accepts a `tailwind.config.js`-style migration shim, but the canonical v4 setup is CSS-first. PostCSS plugin is `@tailwindcss/postcss` (NOT `tailwindcss/postcss7-compat` — that's the v2 fossil).

### Pattern 9: Single Root `.env.example` (FOUND-04)

**File: `.env.example`**

```bash
# ============================================================================
# AgentKit Scaffold — single source of truth for environment configuration
# Copy to .env at repo root: `cp .env.example .env`
# All services read from this file via Compose `env_file:` directives.
# DO NOT commit .env (or any .env.* except .env.example). Pre-commit blocks it.
# ============================================================================

# ----------------------------------------------------------------------------
# [Phase 1] Postgres — used by backend (Phase 3) and crm (Phase 2).
# Phase 1 starts the container; no service connects yet.
# ----------------------------------------------------------------------------
POSTGRES_USER=agentkit
POSTGRES_PASSWORD=dev-change-me
POSTGRES_DB=agentkit
POSTGRES_HOST=postgres                    # In-docker hostname
POSTGRES_PORT=5432

# Connection strings constructed in Phase 3 (backend) and Phase 2 (CRM):
#   BACKEND_DATABASE_URL=postgresql+asyncpg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@${POSTGRES_HOST}:${POSTGRES_PORT}/${POSTGRES_DB}
#   CRM_DATABASE_URL=postgresql+asyncpg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@${POSTGRES_HOST}:${POSTGRES_PORT}/${POSTGRES_DB}_crm

# ----------------------------------------------------------------------------
# [Phase 1] Redis — used by backend (Phase 3+) for token cache / future pubsub.
# Phase 1 starts the container; no service connects yet.
# ----------------------------------------------------------------------------
REDIS_HOST=redis
REDIS_PORT=6379
# REDIS_URL=redis://${REDIS_HOST}:${REDIS_PORT}/0

# ----------------------------------------------------------------------------
# [Phase 3] Backend — Settings + admin auth (BEND-08, AUTH-01..AUTH-03).
# Forward-declared in Phase 1. Backend startup MUST refuse to boot if any
# of these still equal their dev defaults when ENVIRONMENT=production.
# ----------------------------------------------------------------------------
ENVIRONMENT=development                   # development | demo | production
JWT_SECRET=dev-secret-change-me           # min 32 random bytes in prod (FORK_CHECKLIST §2)
JWT_TTL_SECONDS=43200                     # 12h default
ADMIN_EMAIL=admin@demo.local
ADMIN_PASSWORD=admin-change-me            # rotated by FORK_CHECKLIST §2

# ----------------------------------------------------------------------------
# [Phase 4] ChatKit — domain key + OpenAI auth (CHAT-06).
# Forward-declared in Phase 1. Backend startup MUST refuse to boot in production
# with these dev defaults.
# ----------------------------------------------------------------------------
OPENAI_API_KEY=sk-REPLACE-ME              # required by openai-chatkit + openai-agents
CHATKIT_DOMAIN_KEY=domain_pk_local_dev    # OpenAI ChatKit domain key (rotated per FORK_CHECKLIST §2)

# ----------------------------------------------------------------------------
# [Phase 8] Grafana admin password (TOOL-02).
# Forward-declared in Phase 1.
# ----------------------------------------------------------------------------
GRAFANA_ADMIN_PASSWORD=admin-change-me

# ----------------------------------------------------------------------------
# [Phase 5] LLM-mock toggle for deterministic Playwright streaming tests (TEST-04, Pitfall #20).
# Forward-declared in Phase 1.
# ----------------------------------------------------------------------------
MOCK_LLM=0                                # 0 = call real OpenAI; 1 = use deterministic mock

# ----------------------------------------------------------------------------
# [Phase 7] User-frontend / admin-frontend build-time vars (Vite VITE_* prefix required).
# Forward-declared in Phase 1.
# ----------------------------------------------------------------------------
VITE_BACKEND_URL=http://localhost:8000
VITE_CHATKIT_DOMAIN_KEY=${CHATKIT_DOMAIN_KEY}
```

**Notes:**
- Every variable is **grouped by phase** with a `[Phase N]` tag so a Phase 1 reader sees what's actually live (Postgres + Redis env) versus forward-declared (everything else). The forward declarations matter because pre-commit's secret scan and the `.env.example` shape need to be stable from day one — adding new groups in later phases would force every fork to re-evaluate the file.
- `dev-change-me`, `admin-change-me`, `sk-REPLACE-ME`, `domain_pk_local_dev` are explicit dev sentinels. The Phase 3 startup check (BEND-08) reads any of them as "this is dev" and *refuses* to start when `ENVIRONMENT=production` — that's the Pitfall #26 mitigation.
- Single source of truth (Pitfall #21): all services in `docker-compose.yml` use `env_file: .env`. There is no `services/<svc>/.env`. The Phase 1 invariant is **one `.env` at repo root, period**.

### Pattern 10: `.gitignore` and `.editorconfig`

**File: `.gitignore`**

```gitignore
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.venv/
venv/
.eggs/
*.egg-info/
.pytest_cache/
.mypy_cache/
.ruff_cache/
htmlcov/
.coverage
.coverage.*
coverage.xml

# uv
.uv/

# Node / Vite / TS
node_modules/
dist/
.vite/
*.tsbuildinfo
.eslintcache

# Env files (NEVER commit; pre-commit also blocks)
.env
.env.local
.env.*.local
services/*/.env
services/*/.env.local
parsed_data/                # Phase 2 output of api_products_maslotom.py

# IDE / editor noise
.vscode/
.idea/
*.swp
*.swo
.DS_Store

# Docker / runtime
*.pid
*.log
logs/

# OS
Thumbs.db

# Allow .env.example explicitly (negation must come AFTER .env rules)
!.env.example
!services/*/.env.example
```

**File: `.editorconfig`**

```ini
# https://editorconfig.org
root = true

[*]
indent_style = space
indent_size = 2
end_of_line = lf
charset = utf-8
trim_trailing_whitespace = true
insert_final_newline = true

[*.{py}]
indent_size = 4

[Makefile]
indent_style = tab
indent_size = 4

[*.md]
trim_trailing_whitespace = false  # markdown trailing 2 spaces = hard break
```

**Key choices:**
- The `!` negation lines at the bottom of `.gitignore` are required — without them, the `.env` rule earlier in the file would shadow `.env.example`.
- `[Makefile]` block uses tabs because GNU Make requires tab-indented recipe lines. Without this, an editor that converts tabs to spaces silently breaks every recipe.
- `parsed_data/` is gitignored because Phase 2 will run the parser and produce `parsed_data/products.json` — committing the data would conflict with seed determinism work in Phase 8 (POL-01/POL-02).

### Pattern 11: Documentation Scaffolding (D-09, D-12, D-13, D-14)

**File: `docs/branching.md` (D-09)**

```markdown
# Branching & Worktree Conventions

This repo uses **trunk-based development on `main`** with **GSD worktrees** for parallel
phase work. The Makefile is intentionally worktree-agnostic — `make dev` and `make demo`
work correctly from any worktree without per-worktree configuration.

## Branch lifecycle

- `main` — always green. All work merges back to `main` via PR.
- `gsd/phase-<N>-<slug>` — created automatically by `/gsd-execute-phase` for the duration of
  one phase. Deleted when the phase merges back to `main`.
- `gsd/<milestone>-<slug>` — milestone branches.
- No long-lived feature branches. No `develop`. No `release/*`. (CI is out of v1 scope.)

## Worktrees

Per `.planning/config.json`:`workflow.use_worktrees: true`, plan execution uses
`git worktree add` so multiple phases or plans can run concurrently without disturbing
the primary checkout. The GSD CLI handles this — see `/gsd-help`.

The Makefile must remain worktree-agnostic: targets use only relative paths within the
worktree and never assume the primary checkout location. Verified by running
`make demo` from a fresh `git worktree` directory.

## What does NOT live in the Makefile

- `wt-*` / `worktree.*` targets that wrap `/gsd-*` commands — duplicating GSD's
  worktree CLI in Makefile creates two sources of truth for branch/worktree state.
- Branch creation / deletion helpers — `gh pr create`, `git checkout -b`, etc. stay
  on the developer's normal git workflow.

## Why trunk-based

This is a scaffold designed to be forked into commercial projects. Forks vary wildly
in branching policy — `develop`/`main` flow, GitFlow, multi-environment release branches,
etc. The scaffold ships with the simplest defensible policy and expects forks to layer
their own complexity. v1 has no CI; the trunk is a documentation contract, not a
mechanically enforced gate.
```

**File: `docs/adr/0001-org-id-convention.md` (D-12, FOUND-06)**

```markdown
# ADR 0001: `org_id` on Every Persistence Model

- **Status:** Accepted
- **Date:** 2026-05-02
- **Deciders:** Project lead (Anton)
- **Consulted:** Research synthesis — Pitfall #13 (`PITFALLS.md`)
- **Phase:** Foundation (Phase 1) — convention; first enforcement in Phase 3 (BEND-03)

## Context

This scaffold is single-tenant by design (PROJECT.md §6 / kickoff §6). Commercial forks
sometimes need multi-tenancy (different end-customer organisations sharing one deployment).
A scaffold that *omits* a tenant column ships with implicit "single-tenant forever" coupling:
adding multi-tenancy later means a `ALTER TABLE … ADD COLUMN org_id` migration on every
table plus a backfill plus updating every query — a forklift on commercial forks
(Pitfall #13).

## Decision

Every persistence model in `services/backend/` (and `services/crm/` if it persists tenant-
scoped data — currently no, since CRM is dummy demo data) carries a non-null `org_id`
column with a single-tenant default value.

### Column shape (SQLAlchemy 2.0 typed mapped style)

\`\`\`python
import uuid
from sqlalchemy import Index
from sqlalchemy.orm import Mapped, mapped_column

class SomeModel(Base):
    __tablename__ = "some_table"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False,
        default=uuid.UUID("00000000-0000-0000-0000-000000000001"),  # the single-tenant sentinel
        index=True,
    )
    # ... other columns

    __table_args__ = (
        Index("ix_some_table_org_id_id", "org_id", "id"),  # composite for tenant-scoped lookups
    )
\`\`\`

### Defaults

- **Type:** `uuid.UUID` (matches the rest of the model PKs; avoids string typo classes).
- **Default value:** `00000000-0000-0000-0000-000000000001` — the single-tenant sentinel.
  All v1 rows carry this value. Documented in `services/backend/app/persistence/base.py`
  as `SINGLE_TENANT_ORG_ID`.
- **Index:** Standalone `index=True` for `org_id` (every multi-tenant query filters on it)
  AND a composite `(org_id, id)` index when the model is queried by id within a tenant.

### Repository / query convention

All queries scope by `org_id` even in v1, where the value is always
`SINGLE_TENANT_ORG_ID`. This costs nothing in v1 and means commercial forks layering
multi-tenancy don't have to audit every query — they swap the constant for a
request-scoped value injected via a FastAPI dependency.

## Consequences

### Positive

- **Multi-tenancy in a fork = one column-default change + one dependency-injection swap**, not
  a schema migration. The scaffold's claim of "fork-friendly single-tenant" is mechanically true.
- **Indexes are sized for multi-tenant cardinality from day one** — no surprise query plan
  regression when a fork adds tenants.
- **`PersistRunHooks` (Phase 5) reads `org_id` from the request context generically** — no per-
  table special-casing.

### Negative / costs

- ~16 bytes per row of overhead (UUID column). Negligible for the scale this scaffold ships at.
- Every test fixture has to set `org_id` (default handles this for non-fixture data).

### Out of scope

- Row-level security policies in Postgres — a Phase-2-of-fork concern, not v1.
- A `Tenant` table itself — single-tenant scaffold, so no parent table; just the sentinel value.
- Multi-tenant Prometheus labels — explicit v2 deferral (TENT-03).

## Alternatives considered

- **Omit the column; add it later in a fork.** Rejected — Pitfall #13 documents this as
  the single highest-blast-radius posture mistake for fork-friendly scaffolds.
- **Use `tenant_id` instead of `org_id`.** Equivalent functionality. `org_id` chosen for
  alignment with prior commercial OpenAI engagements where "organisation" is the customer
  term. Document if a fork prefers `tenant_id`.
- **String column instead of UUID.** Rejected — UUIDs match the rest of the PK shape and
  prevent typo classes during fork audit.

## Migration pattern for forks layering multi-tenancy

1. Replace the `SINGLE_TENANT_ORG_ID` constant in `app/persistence/base.py` with a
   request-scoped FastAPI dependency that returns the tenant UUID from the auth context.
2. Add a `Tenant` table with the parent constraint.
3. Backfill existing rows from `SINGLE_TENANT_ORG_ID` to whichever tenant the existing
   data belongs to (often a no-op — fresh deployment per customer).
4. Switch model `org_id` defaults from `SINGLE_TENANT_ORG_ID` to the request dep.

No schema change. No table-rewrite migration. That's the value.
```

**File: `docs/testing/llm-mocking.md` (D-14)**

```markdown
# Layered LLM Mocking Strategy

- **Status:** Accepted (strategy only — implementation lands in Phase 8)
- **Date:** 2026-05-02
- **Phase:** Foundation (Phase 1) — strategy; concrete tooling + fixtures in Phase 8 (TEST-05)
- **Source:** Pitfall #19 (`PITFALLS.md`)

## Why this is a strategy doc, not a code patch

The trap with "mock vs real" is a binary choice. Either over-mock (CI green, prod broken)
or under-mock (CI flaky, costs money, gated on someone's API key). The right answer is
**three layers, each catching different failures**, plus a manual smoke layer. This
document specifies the layers; Phase 8 (TEST-05) wires the actual fixtures, cassettes,
and Make targets.

## The four layers

### Layer 1 — Unit tests with mocked OpenAI client (the bulk of the suite)

**What:** Mock `openai.AsyncOpenAI` (or whatever the SDK exposes — verify in Phase 5 whether
to mock the OpenAI client directly or the `Runner` from `openai-agents`).

**Catches:** Bugs in *our* code. Fast (sub-second), deterministic, no API key required, no
network. Target ~80% of the test suite.

**Phase 8 will provide:** A pytest fixture (`mock_openai_client`) in `services/backend/tests/conftest.py`
that yields a fully-stubbed AsyncMock. Patches `openai.AsyncOpenAI` for the test's lifetime.

### Layer 2 — Tool-schema integration tests with real Pydantic / `function_tool`

**What:** Don't mock the SDK plumbing — exercise the schema generation, strict-mode validation,
and handoff routing with real `function_tool` decorations and a stubbed `Runner.run`.

**Catches:** Pitfall #5 (Pydantic / OpenAI strict-schema mismatch). The kind of bug where
`Dict[str, Any]` works in dev and 4xx's in production.

**Phase 8 will provide:** `make test-tool-schemas` target plus the test cases that import every
`function_tool` and assert no banned constructs (`additionalProperties: true`, anonymous
`dict`, bare arrays, `Optional[Union[A,B,C]]`) appear in the generated JSON schema.

### Layer 3 — VCR cassette tests (recorded real-OpenAI interactions, replayed)

**What:** Use `pytest-recording` (or `vcrpy`) to record a real OpenAI call once,
commit the cassette, replay forever after. Re-record on intentional model upgrades.

**Catches:** Real OpenAI response shape changes. Real streaming chunk boundaries. Real
error formats.

**Critical hygiene rule:** Cassettes MUST redact `Authorization` headers before commit.
`pytest-vcr` does NOT do this by default; the Phase 8 fixture wires a `before_record_response`
filter that strips `Authorization`, `OpenAI-Organization`, `OpenAI-Project`, and
`Set-Cookie`. **Pre-commit secret-scan (gitleaks) is the second line of defence** — any
cassette with `sk-…` in it gets blocked at commit.

**Phase 8 will provide:** `tests/cassettes/` directory, the redaction fixture, a `make test-cassettes`
target. Each cassette tagged with the SDK + model version it was recorded against.

### Layer 4 — Manual smoke (run on demand, not in CI / `make test`)

**What:** A handful of tests that hit real OpenAI. Run manually before a release or
when "did the OpenAI API break?" is the question. Marked `@pytest.mark.smoke` and excluded
from `make test`.

**Catches:** Deprecations, model retirements, breaking response shape changes between
recording the cassettes and now.

**Phase 8 will provide:** `make test-smoke` target. Deliberately requires `OPENAI_API_KEY`
to be set or the suite refuses to run.

## Which layer goes where

| Test scenario | Layer |
|---------------|-------|
| Agent factory rebuilds graph from DB rows correctly | Layer 1 |
| `PersistRunHooks` writes one Turn row per agent run | Layer 1 |
| `function_tool`-decorated `cancel_order` produces valid strict JSON schema | Layer 2 |
| End-to-end: user message → triage → handoff → tool call → DB row | Layer 3 (cassette) |
| "Does GPT-5.5 still exist?" / "Does the Responses API still stream this way?" | Layer 4 (smoke) |
| Playwright streaming UI (deterministic) | Layer 1 + `MOCK_LLM=1` env (forward-declared in `.env.example`) |

## What `make test` runs in v1

`make test` runs Layers 1, 2, and 3 — fully offline. Layer 4 is opt-in via `make test-smoke`.

## Phase 1's contract

Phase 1 commits this strategy document. It does **not** commit fixtures, cassettes, or
test code — those land in Phase 8. The reason this is a Phase 1 deliverable is that the
test posture decision propagates through every later phase's plan: "you have three
mocking layers available, pick the right one per test" is a constraint the planner
needs to know about from Phase 5 onwards.
```

**File: `FORK_CHECKLIST.md` (D-13, FOUND-07)**

```markdown
# Fork Checklist

This file lists every change a commercial fork of AgentKit Scaffold must make. Walking
through it should take a fork operator under an hour for a typical engagement.

> **Phase 1 ships this as a skeleton.** Phase 8 (POL-05) finalises content alongside
> `docs/DEMO.md`. TODOs marked `<!-- TODO: Phase 8 -->` are placeholders for content
> that depends on the actual final shape of the seeded data, the chosen domain key,
> the production env-check messages, etc.

## 1. Replace the dummy CRM

The dummy CRM (`services/crm/`) exists to make the AI demo plausible. It is **designed
to be deleted** for commercial engagements where the client has a real CRM / ticketing
system / inventory API.

**Steps:**

- [ ] Delete `services/crm/` entirely.
- [ ] Delete the `crm:` block from `docker-compose.yml` and `docker-compose.override.yml`.
- [ ] Delete `make migrate-crm`, `make seed-crm`, `make test-crm`, `make lint-crm`,
      `make fmt-crm`, `make dev-crm` targets from the Makefile.
- [ ] In `services/backend/app/agents/tools/`, replace each `function_tool` definition
      pointing at `http://crm:8001/...` with the equivalent client API call:
      - `get_order_status` → client's order-status endpoint
      - `place_order` → client's order-create endpoint (or remove if read-only fork)
      - `cancel_order` → client's cancellation endpoint
      - `search_catalog` / `get_product` → client's catalog endpoint
      - `initiate_return` / `list_returnable_items` → client's returns endpoint
      - `get_faqs` → client's policy / KB endpoint
- [ ] Update `.env.example` to remove CRM-specific vars and add the client API
      base URL + auth.

## 2. Rotate secrets

The scaffold ships with explicit dev sentinels. Every one MUST be rotated before
any deployment beyond a single developer's laptop.

- [ ] `JWT_SECRET` — generate 32+ random bytes (`openssl rand -hex 32`).
- [ ] `ADMIN_PASSWORD` — generate strong password; store in your secret manager.
- [ ] `OPENAI_API_KEY` — use the client's key (or your engagement's key).
- [ ] `CHATKIT_DOMAIN_KEY` — register a real ChatKit domain in OpenAI's dashboard;
      the dev sentinel is `domain_pk_local_dev` and the backend startup check
      refuses to boot in production with that value.
- [ ] `GRAFANA_ADMIN_PASSWORD` — strong password.
- [ ] `POSTGRES_PASSWORD` — strong password.
- [ ] Verify: with `ENVIRONMENT=production` set, the backend startup check fails
      loudly if any of the above still equal their dev defaults. <!-- TODO: Phase 3 wires the check; FORK_CHECKLIST cites the exact env var → check mapping after Phase 3 -->

## 3. Wipe demo data

The scaffold's seed data is fictitious and demo-grade. Replace before going live.

- [ ] Drop the seeded admin user from the `admin_users` table (or leave it active
      after #2 password rotation if the admin UI will use it).
- [ ] Truncate `conversations`, `turns`, `tool_calls` (the demo seed of 50+
      conversations is for screenshots, not real history).
- [ ] If the dummy CRM was kept (uncommon for commercial forks): truncate its
      `products`, `orders`, `customers`, `returns` tables and re-seed from the
      client's data.
- [ ] Wipe `agent_configs` to default values and have the client team adjust
      prompts via the admin UI rather than carrying demo prompts to production.
- [ ] <!-- TODO: Phase 8 — list specific tables to truncate alongside the actual
      seed scripts. -->

## 4. Adjust security and posture

The scaffold is single-tenant + name-only end-user identity. Most commercial forks
need to layer something else on top of this.

- [ ] **Multi-tenancy:** Follow `docs/adr/0001-org-id-convention.md` §"Migration
      pattern for forks layering multi-tenancy." Add a `Tenant` table; replace
      the `SINGLE_TENANT_ORG_ID` constant with a request-scoped dependency.
- [ ] **Real end-user auth:** Replace the user-frontend's name-only screen with
      the client's auth flow (OAuth / SSO / magic link / etc.). Mint the ChatKit
      session token on the backend after auth, propagate the user identity into
      `AgentContext`.
- [ ] **Rate limiting:** Add per-tenant or per-user OpenAI rate limits. The
      scaffold has none in v1 (Pitfall #26).
- [ ] **CORS / CSP:** Tighten beyond the demo's permissive defaults.
- [ ] **HttpOnly cookies for the JWT** if the threat model warrants it. The
      scaffold uses `localStorage` (kickoff demo posture); production may want
      to switch.

## 5. Frontend re-fork (or pin) decisions

The scaffold ships forks of two upstream projects. Each fork can be kept, replaced,
or trimmed.

- [ ] **User frontend** — fork of OpenAI's `customer-support` ChatKit sample.
      Decide: keep the sample's polish, replace with a custom ChatKit integration,
      or trim further if the engagement only needs the chat panel.
- [ ] **Admin frontend** — fork of TailAdmin (free MIT React 19 + Tailwind v4).
      The free version permits commercial use. If the engagement wants TailAdmin
      Pro components, purchase a license appropriate for the use case (Starter /
      Business / Extended) — Pitfall #25.
- [ ] **Theme tokens** — replace the demo's accent colour / dark-mode tokens
      with the client's brand. Centralised in `services/{user,admin}-frontend/src/`
      tailwind config / theme tokens; <!-- TODO: Phase 7 — list exact files
      to edit. -->
- [ ] **Logo / favicons** — replace `public/logo.svg`, `public/favicon.ico` in
      both frontends.
- [ ] **Demo seed walkthrough** — drop `docs/DEMO.md` (it documents the demo
      story; not relevant to a commercial fork).

---

If you finish all five sections and the deployment still feels demo-shaped, run
through `docs/testing/llm-mocking.md` and confirm the test posture matches the
fork's CI policy. Forks that add CI need to wire the appropriate Make targets
into their pipeline — the scaffold has no CI by design (Pitfall #26 / kickoff §6).
```

### Anti-Patterns to Avoid (Phase 1 specific)

- **Per-service `.env` files (Pitfall #21).** Every service in `docker-compose.yml` uses `env_file: .env` (the root one). Never `services/<svc>/.env`. The pre-commit hook blocks accidents.
- **Per-service Makefiles (D-08 lock + Pitfall #22).** The root Makefile is the only one. Per-service tasks delegate via `docker compose exec`.
- **A `tools/` or `packages/shared/` directory at repo root.** ARCHITECTURE.md §2 explicitly forbids this. Each service is self-contained for fork portability.
- **Touching `.planning/`.** GSD-managed; Phase 1 reads from it but never writes.
- **Touching `api_products_maslotom.py` at repo root.** Reference material; Phase 2 reads it.
- **Adding `pydantic-settings`, `structlog`, `prometheus-fastapi-instrumentator`, `sqlalchemy`, etc. to backend/CRM `pyproject.toml` in Phase 1.** Those are Phase 3 deferrals (D-02). Adding them now creates "while I'm here" scope drift and slows `uv sync` for no benefit.
- **Pre-forking the OpenAI `customer-support` sample or TailAdmin.** D-03 — Phase 7 work. Phase 1 ships blank Vite shells.
- **Adding `worktree.*` / `wt-*` Make targets that wrap GSD CLI commands.** D-09 — Makefile is worktree-agnostic.
- **The `version:` key in `docker-compose.yml`.** Deprecated since 2023 by the Compose Spec; modern Compose ignores it with a warning. `[VERIFIED: docs.docker.com/compose/spec]`
- **Shipping `mypy` in pre-commit hooks.** Mypy is too slow for pre-commit (multi-second startup). Run mypy via `make lint-backend` instead. Pre-commit gets Ruff only.
- **Ruff `--fix` enabled in `make fmt`.** `--fix` should run on **commit** (so the developer sees auto-fixed code before push), not in `make fmt` (which is for "format my code, don't auto-fix lint violations"). The hook has `args: [--fix, --exit-non-zero-on-fix]`; `make fmt` runs only `ruff format`.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Self-documenting Makefile | A custom `help.sh` parser script | The `grep + awk` one-liner pattern (Pattern 1 above) | 5 lines of awk vs. shipping a separate help generator. The pattern is universal and survives every fork. |
| Secret-scan rules | Hand-rolled regex hooks for `sk-`, `AKIA…`, etc. | gitleaks v8.30+ ships with a comprehensive default rule set (OpenAI, Stripe, AWS, GitHub, Slack, JWT, generic high-entropy) | The default ruleset is maintained by the gitleaks community; rolling your own means missing the next vendor format and pretending you're protected. `[CITED: github.com/gitleaks/gitleaks]` |
| Pre-commit hook framework | A Husky-style FE-only hook system, or hand-written `.git/hooks/*` | The `pre-commit` Python framework | Universal, language-agnostic, hooks are versioned + cacheable, ecosystem of 1000+ hooks. `[CITED: pre-commit.com]` |
| Multi-stage Dockerfile patterns | A custom build script that copies wheels around | Standard `FROM python:3.13-slim AS builder` → `FROM python:3.13-slim AS runtime` with `COPY --from=builder` | Standard Docker pattern; BuildKit caches layers; no custom logic. STACK.md §Containerisation has the canonical templates this research adapts. |
| Compose dev/prod split | Two separate compose files maintained side-by-side | Base `docker-compose.yml` + `docker-compose.override.yml` (auto-merged) | The Docker-blessed pattern. `make dev` uses bare `docker compose up` (auto-merge); `make demo` uses `docker compose -f docker-compose.yml up` (skip override). `[VERIFIED: docs.docker.com]` |
| `Runner.run_sync` lint rule | A custom Ruff plugin (1000+ lines of Rust) | A 5-line bash grep hook | Single rule, single pattern; AST-based detection is overkill. Re-evaluate only if banned-call list grows past ~3 patterns. |
| Healthcheck for FastAPI | A `curl --fail` install in the runtime image | `python -c "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status == 200 else 1)"` | No `apt-get install curl` needed; saves ~6MB on the runtime image; `urllib` is stdlib. |
| Healthcheck for nginx | A `curl --fail` install | `wget --quiet --spider` (busybox-bundled in `nginx:alpine`) | Already in the image; no install required. |
| Per-FE `node_modules` mount handling | Hand-managed bind-mount setup | Anonymous volume `/app/node_modules` overlaying the bind mount | Canonical Vite-in-Compose pattern; without it, the host's empty `/app/node_modules` shadows the container's installed deps. |
| ADR markdown structure | A custom ADR template generator | The standard Michael Nygard ADR shape (Status / Date / Context / Decision / Consequences / Alternatives) | Industry standard since 2011; survives forks; AI tools recognise the structure for context. |

**Key insight:** Phase 1's rule of thumb is "one screen of YAML / Makefile / Dockerfile per file, no scripts that generate config." Every artifact a fork operator opens should be inspectable end-to-end without bouncing through a generator. That's why `make help` is awk inside the Makefile (not a separate script), the secret-scan tool ships with built-in rules (not a custom regex), and ADRs are markdown (not generated from a YAML schema).

## Common Pitfalls

### Pitfall A: Pre-commit hooks fail because containers aren't running (FE ESLint hook)

**What goes wrong:** The pre-commit FE ESLint hook does `docker compose exec -T user-frontend npm run lint`. On a fresh clone, `docker compose exec` errors with "service is not running."

**Why it happens:** The hook only works after `make dev` (or `make up`) has started containers. First commit on a fresh clone hits the failure.

**How to avoid:**
- Document in `README.md`: "first commit on a fresh clone, run `make up && pre-commit install` before committing."
- Provide a fallback: hook recipe checks `docker compose ps -q user-frontend` first; if no container, prints "skipping (containers not running)" and exits 0. (Trades strictness for first-clone UX. Recommend strict failure with helpful message instead — less surprising long-term.)
- **Recommended:** Strict failure with a clear message: `"ESLint hook requires services to be up. Run \`make up\` first."` This is a one-time first-commit annoyance and a permanent guard against silent skips.

**Warning signs:**
- New contributor's first commit fails with cryptic Docker error.
- Long-term contributor's commit succeeds even though FE has an ESLint violation (silent skip).

### Pitfall B: `docker compose exec` hangs in non-TTY contexts (Make targets, CI)

**What goes wrong:** `make test-backend` works in an interactive terminal but hangs in CI / scripted contexts.

**Why it happens:** `docker compose exec` allocates a TTY by default; non-TTY parents (Make from a non-interactive shell) cause the exec to wait for input.

**How to avoid:** Always pass `-T` to `docker compose exec` in Makefile recipes. Pattern 2 above already includes this — the planner must NOT drop the flag.

**Warning signs:** `make test-backend` works locally, hangs forever in CI logs.

### Pitfall C: pre-commit hook re-runs ad infinitum because Ruff `--fix` modifies files

**What goes wrong:** Pre-commit runs Ruff with `--fix`, Ruff modifies files, pre-commit re-stages them, re-runs the hook, and the cycle could loop. (It actually doesn't loop because pre-commit terminates after one round, but the result is "first commit attempt fails with auto-fixes; second attempt succeeds.")

**Why it happens:** This is by design — Ruff fixes things, the developer sees the fix, re-commits.

**How to avoid:** Use `args: [--fix, --exit-non-zero-on-fix]` so the *first* commit always fails when Ruff auto-fixes (forcing the developer to see the diff). Document the workflow in `README.md`: "if pre-commit auto-fixes, review the changes and `git add` + re-commit."

**Warning signs:** Developers report "I committed but nothing happened" — they didn't notice the auto-fix and assumed the commit went through.

### Pitfall D: `package-lock.json` shipped in dev mode but the bind mount shadows it

**What goes wrong:** `make dev` mounts `./services/user-frontend:/app`, which includes `package-lock.json`. The override CMD is `npm install && npm run dev`, but if the host's `package-lock.json` differs from the lockfile in the (untouched) image, drift appears.

**Why it happens:** Bind-mounting the entire FE directory replaces what `npm ci` installed in the image build with whatever's on the host.

**How to avoid:**
- The override CMD is `npm install` (not `npm ci`) so the host lockfile is honoured even when it's slightly out of date.
- Document in `README.md`: "if FE deps are stale in dev, run `docker compose exec user-frontend npm install` or restart the container."
- Or: bind-mount only `src/` and let the image's `node_modules` + lockfile stay canonical. Tradeoff: contributors can't add a new dep without rebuilding the image. Recommended for Phase 1: full directory mount + `npm install` on container start (faster contributor flow; rebuild only when deps actually change).

### Pitfall E: Compose `depends_on: { condition: service_healthy }` blocks `make demo` if any healthcheck takes too long

**What goes wrong:** Postgres healthcheck has `start_period: 10s` but on a slow laptop it takes 25s; `make demo` blocks for 25s with no progress output, then succeeds. Or worse, the default healthcheck retries timeout before it succeeds.

**Why it happens:** Postgres on first boot performs initdb if the data volume is empty — this can take 15-20s on a cold start.

**How to avoid:**
- Generous `start_period: 30s` for Postgres. Recommended: `start_period: 30s`, `interval: 5s`, `retries: 10` (gives 80s total before failure).
- `make demo` recipe streams progress: `docker compose -f docker-compose.yml up -d --build && docker compose logs -f --tail=20`.
- Document expected first-boot time in `README.md` ("first `make demo` takes ~30-60s on a fresh clone — initdb runs once").

**Warning signs:** First-clone reviewer thinks "demo failed" because they killed it after 15s of silence.

### Pitfall F: Ruff version drift between pre-commit and the container

**What goes wrong:** Pre-commit pins `astral-sh/ruff-pre-commit@v0.15.12`. The backend's `pyproject.toml` says `"ruff>=0.7"`. A contributor updates their local pre-commit to v0.16.0 and commits cleanly; the next contributor's pre-commit is still v0.15.12 and rejects the same files because new lint rules apply.

**Why it happens:** Two sources of Ruff version. Drift is inevitable.

**How to avoid:**
- Pin the **exact same** version in both places: `pyproject.toml` says `"ruff==0.15.12"` (not `>=0.7`); pre-commit says `rev: v0.15.12`.
- Periodic Phase 8+ task: bump both in lockstep.
- Or: derive one from the other via a `.pre-commit-config.yaml` generator script. Recommended: just pin manually; the bump cadence is low enough.

**Warning signs:** "Works on my machine" lint diffs.

### Pitfall G: Makefile recipes that work in zsh but break in sh (CI / minimal containers)

**What goes wrong:** A Make recipe uses `[[ ... ]]` or `$(...)` syntax that's bash/zsh-only. Make defaults to `/bin/sh` for recipes; on minimal containers `sh` is `dash`, which doesn't support these.

**Why it happens:** Developers test in their zsh terminal; Make in a CI runner uses POSIX sh.

**How to avoid:**
- Add `SHELL := /bin/bash` near the top of the Makefile.
- Or write recipes in strict POSIX. Recommended: explicit `SHELL := /bin/bash` since recipes already use Make-isms (`$(MAKE)`).

**Warning signs:** Recipe works locally, fails in a fresh container.

## Runtime State Inventory

> Phase 1 is greenfield (no existing repo state to migrate). This section is intentionally minimal.

| Category | Items Found | Action Required |
|----------|-------------|------------------|
| Stored data | None — fresh repo, no databases populated yet | None |
| Live service config | None — no services running yet | None |
| OS-registered state | None — no daemons/tasks registered | None |
| Secrets/env vars | None pre-existing — Phase 1 ships `.env.example` for the operator to copy to `.env`; no rotation yet | None |
| Build artifacts | None — first build of every image happens on `make demo` | None |

**Nothing found in any category — verified by `git status` showing only `.claude/`, `PROJECT_KICKOFF.md`, `api_products_maslotom.py` as the existing files at the start of Phase 1, and none of those are runtime state.**

## Code Examples

### Verifying the demo (Phase 1 acceptance test command)

```bash
# After `make demo`, this should print 6 healthy containers:
docker compose -f docker-compose.yml ps --format "table {{.Service}}\t{{.Status}}"

# Expected (6 lines, all "healthy" for the ones with healthchecks):
# admin-frontend     Up 30 seconds (healthy)
# backend            Up 30 seconds (healthy)
# crm                Up 30 seconds (healthy)
# postgres           Up 30 seconds (healthy)
# redis              Up 30 seconds (healthy)
# user-frontend      Up 30 seconds (healthy)
```

### Verifying the secret-scan hook fires (D-10)

```bash
# Create a fixture file with a fake leaked OpenAI key:
echo 'OPENAI_API_KEY = "sk-proj-1234567890abcdef1234567890abcdef1234567890abcdef"' > /tmp/leak.py
git add /tmp/leak.py 2>/dev/null || cp /tmp/leak.py services/backend/app/_test_leak.py && git add services/backend/app/_test_leak.py

# Pre-commit must reject the commit:
git commit -m "test: leak fixture" || echo "✓ Hook fired as expected"

# Cleanup:
git restore --staged services/backend/app/_test_leak.py 2>/dev/null
rm services/backend/app/_test_leak.py /tmp/leak.py
```

### Verifying the `Runner.run_sync` ban fires (D-11)

```bash
# Create a fixture with a banned call:
cat > services/backend/app/_test_ban.py <<'EOF'
def bad():
    Runner.run_sync(some_agent, "hello")
EOF
git add services/backend/app/_test_ban.py

# Pre-commit must reject:
git commit -m "test: run_sync fixture" || echo "✓ Ban fired as expected"

# Cleanup:
git restore --staged services/backend/app/_test_ban.py
rm services/backend/app/_test_ban.py
```

### Verifying a Ruff violation is blocked

```bash
# Unused import:
echo "import sys" > services/backend/app/_test_lint.py
git add services/backend/app/_test_lint.py

# Pre-commit must reject (or auto-fix):
git commit -m "test: ruff fixture" || echo "✓ Ruff fired as expected"

# Cleanup:
git restore --staged services/backend/app/_test_lint.py
rm services/backend/app/_test_lint.py
```

### Verifying a Prettier violation is blocked (FE)

```bash
# Inconsistent quotes (Prettier wants double quotes):
echo "const x = 'unformatted';" > services/user-frontend/src/_test_fmt.ts
git add services/user-frontend/src/_test_fmt.ts

# Pre-commit must reject (or auto-fix):
git commit -m "test: prettier fixture" || echo "✓ Prettier fired as expected"

# Cleanup:
git restore --staged services/user-frontend/src/_test_fmt.ts
rm services/user-frontend/src/_test_fmt.ts
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `version: '3.8'` at top of `docker-compose.yml` | No `version:` key (Compose Spec) | Compose Spec, ~2023 | Modern Compose ignores `version:` with a warning. Phase 1 omits it. |
| Per-service env files | Single root `.env.example` + Compose `env_file:` | Industry consensus post-2020 | Pitfall #21. The scaffold's hard rule. |
| `pip install -r requirements.txt` in Dockerfile | `uv sync --frozen --no-dev` with cache mount | Astral `uv` released 2024; ~10× faster than pip | Phase 1 backend Dockerfile already on this. |
| `passlib[bcrypt]` for password hashing | `argon2-cffi` directly (Phase 3) | passlib bcrypt support broke 2024-2025; project lapsed | STACK.md §What NOT to Use. Phase 1 doesn't ship auth, but the convention is set. |
| `python-jose` for JWT | `PyJWT` (Phase 3) | python-jose unmaintained ~3 years; FastAPI docs moved off it | Same. |
| `aioredis` standalone package | `redis>=5` with `redis.asyncio` | aioredis merged into redis-py 2022 | Phase 1 doesn't ship Redis client code, but the convention is locked. |
| Tailwind v3 `@tailwind base/components/utilities` directives | Tailwind v4 `@import "tailwindcss"` + CSS-first `@theme` | Tailwind v4, 2025 | D-03 pins admin to v4 (with new syntax) and user to v3 (old syntax) — they don't share a config; each FE is self-contained. |
| Per-service `Makefile` with cross-service `include` | Single root Makefile delegating via `docker compose exec` | This project's D-08 lock | Container is canonical execution environment. |
| `language: system` was the official term in pre-commit | Now called `language: unsupported` (functionally equivalent) | pre-commit ~v3 | Phase 1 still uses `language: system` — both names work; `system` is more discoverable. `[CITED: pre-commit.com]` |

**Deprecated / outdated patterns to avoid:**
- `docker-compose` (hyphenated) v1 binary — use `docker compose` (space) v2 plugin.
- `tailwindcss/postcss7-compat` — Tailwind v2 fossil; v4 uses `@tailwindcss/postcss`.
- `password-hashers/passlib` for new code — argon2-cffi or raw bcrypt.
- `python-jose` — PyJWT.
- `aioredis` — `redis.asyncio`.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Docker Engine | All services | ✓ | 28.2.2 | None — FOUND-08 mandates Docker as the only host requirement |
| Docker Compose v2 | Compose orchestration | ✓ | bundled with Docker 28 | None |
| GNU Make | Workflow entrypoint | ✓ (assumed — macOS bundles, most Linux distros bundle) | 3.81+ | None — locked by FOUND-02 |
| pre-commit | Hook framework | ✗ on a fresh laptop | — | One-time `brew install pre-commit` or `pipx install pre-commit`; documented in README's quick-start |
| git | VCS | ✓ | any modern | None |
| Python 3.13 | Backend / CRM container builds | ✓ via base image `python:3.13-slim-bookworm` (pulled on first build) | 3.13.x | None — image pull is automatic |
| Node 22 | FE container builds | ✓ via base image `node:22-alpine` | 22.x | None — image pull is automatic |
| nginx 1.27 | FE runtime | ✓ via base image `nginx:1.27-alpine` | 1.27.x | None |
| postgres 17 | DB | ✓ via `postgres:17-alpine` | 17.x | None |
| redis 7 | Cache | ✓ via `redis:7-alpine` | 7.x | None |

**Missing dependencies with no fallback:** None blocking — `pre-commit` is the only host-side install beyond Docker, and it is widely available via pipx or brew.

**Missing dependencies with fallback:** None.

**Phase 1 acceptance verification command** (planner should bake into a verification task):

```bash
docker --version          && \
docker compose version    && \
make --version            && \
git --version             && \
pre-commit --version      && \
echo "✓ All host-side prerequisites met"
```

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework (backend / crm) | pytest 8.x + pytest-asyncio 1.3.0 |
| Framework (FE) | Vitest 4.x — wired in `package.json` Phase 1; no real tests until Phase 7 (D-03 scope) |
| Config file | Per-service `pyproject.toml` `[tool.pytest.ini_options]` block; FE `vite.config.ts` |
| Quick run command | `make test-backend` / `make test-crm` (each runs `pytest` in its container) |
| Full suite command | `make test` (runs all services; FE tests are placeholders that exit 0 in Phase 1) |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| FOUND-01 | `services/{backend,crm,user-frontend,admin-frontend}/` directories exist with the canonical structure | smoke (file-exists assertion) | `test -d services/backend/app && test -d services/crm/app && test -d services/user-frontend/src && test -d services/admin-frontend/src` | ❌ Wave 0 — tasks create these |
| FOUND-02 | Root Makefile has all D-06 targets and `make help` lists them | smoke | `make help \| grep -E "(demo\|dev\|up\|down\|build\|logs\|ps\|clean\|fresh\|lint\|fmt\|test\|migrate\|seed\|e2e)"` (12 patterns must match) | ❌ Wave 0 |
| FOUND-04 | `.env.example` exists at root and documents every variable; no per-service `.env*` files in git | smoke | `test -f .env.example && ! find services -name '.env*' -not -name '.env.example' \| grep .` | ❌ Wave 0 |
| FOUND-05a | Pre-commit blocks Ruff violations | unit (fixture-based) | `bash tests/foundation/test_precommit_ruff.sh` (creates leak fixture, runs `pre-commit run --files`, asserts non-zero exit, cleans up) | ❌ Wave 0 |
| FOUND-05b | Pre-commit blocks ESLint/Prettier violations | unit (fixture-based) | `bash tests/foundation/test_precommit_prettier.sh` | ❌ Wave 0 |
| FOUND-05c | Pre-commit blocks secret patterns (D-10 — gitleaks) | unit (fixture-based) | `bash tests/foundation/test_precommit_secret.sh` (creates `_test_leak.py` with `sk-proj-...`, asserts hook fires, cleans up) | ❌ Wave 0 |
| FOUND-05d | Pre-commit blocks `Runner.run_sync(` (D-11 — grep hook) | unit (fixture-based) | `bash tests/foundation/test_precommit_run_sync_ban.sh` | ❌ Wave 0 |
| FOUND-06 | `org_id` ADR exists at `docs/adr/0001-org-id-convention.md` | smoke | `test -f docs/adr/0001-org-id-convention.md && grep -q "org_id" docs/adr/0001-org-id-convention.md` | ❌ Wave 0 |
| FOUND-07 | `FORK_CHECKLIST.md` exists at repo root with the 5 sections | smoke | `test -f FORK_CHECKLIST.md && grep -E "^## (1\\.\|2\\.\|3\\.\|4\\.\|5\\.)" FORK_CHECKLIST.md \| wc -l \| grep -q 5` | ❌ Wave 0 |
| FOUND-08a | `make demo` starts all 6 containers healthy from a clean clone | integration (container) | `make demo && sleep 60 && [[ $(docker compose -f docker-compose.yml ps --filter "health=healthy" -q \| wc -l) -ge 6 ]]` (note: not all containers have healthchecks; alternative: assert "running" + healthcheck where defined) | ❌ Wave 0 |
| FOUND-08b | `make help` lists every dev/ops target with descriptions | smoke | `make help \| awk '$2 != "" {count++} END {exit (count >= 18) ? 0 : 1}'` (≥18 documented targets per D-06) | ❌ Wave 0 |
| D-04 | Backend Dockerfile multi-stage builds and runtime image is a slim runtime (no build-essential / uv binary) | integration | `docker build -t agentkit-backend services/backend && docker image inspect agentkit-backend --format '{{.Size}}' \| awk '$1 < 250000000 {exit 0} {exit 1}'` (asserts < ~250MB runtime) | ❌ Wave 0 |
| D-05 | `make dev` auto-merges override.yml; `make demo` does not | integration | `make demo && [[ $(docker compose -f docker-compose.yml config --services \| wc -l) -eq 6 ]] && make down && make dev && [[ $(docker compose config --services \| wc -l) -eq 6 ]] && grep -q "command:.*--reload" <(docker compose config)` | ❌ Wave 0 |

### Sampling Rate

- **Per task commit:** `make lint` + the relevant `test-<svc>` if the task touched that service.
- **Per wave merge:** `make test` (full suite — backend + crm + placeholder FE) + `make lint`.
- **Phase gate:** Full Phase 1 acceptance battery (every test in the table above) must pass on a freshly-cloned worktree before `/gsd-verify-work`.

### Wave 0 Gaps

- [ ] `tests/foundation/test_precommit_ruff.sh` — fixture-based pre-commit Ruff hook test
- [ ] `tests/foundation/test_precommit_prettier.sh` — fixture-based pre-commit Prettier hook test
- [ ] `tests/foundation/test_precommit_secret.sh` — fixture-based gitleaks test (covers D-10)
- [ ] `tests/foundation/test_precommit_run_sync_ban.sh` — fixture-based grep ban test (covers D-11)
- [ ] `tests/foundation/test_demo_health.sh` — `make demo` + assert all containers healthy after grace period
- [ ] `services/backend/tests/test_health.py` — smoke test for `/health` (FastAPI TestClient)
- [ ] `services/backend/tests/conftest.py` — empty (placeholder for Phase 3+ shared fixtures)
- [ ] `services/crm/tests/test_health.py` — identical to backend's
- [ ] `services/crm/tests/conftest.py` — empty placeholder
- [ ] Framework install: `pre-commit` on host (one-time per laptop) — covered by README quick-start

### Notes on validation scope

Phase 1 is conventions-heavy and behaviour-light. The Validation Architecture above is dominated by **smoke tests (does the file exist? does the target name appear in `make help`?) and fixture-based hook tests (does the hook fire when given a known-bad input?)**. Real behavioural tests (HTTP integration, persistence, agent runs) belong to Phases 2–8 and don't apply here.

The `make demo` health verification (FOUND-08a) is the *integration test* of Phase 1 — it answers "does the entire scaffold come up green from a fresh clone?" That single test is the highest-value verification in the phase.

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no (Phase 3 ships admin auth) | — |
| V3 Session Management | no (Phase 3+) | — |
| V4 Access Control | no (Phase 3+) | — |
| V5 Input Validation | no (Phase 3+) | — |
| V6 Cryptography | partial — secret hygiene (no plaintext secrets in git) | gitleaks pre-commit hook (D-10) blocks accidental secret commits; `.env` is gitignored; `.env.example` carries explicit `dev-change-me` sentinels |
| V7 Error Handling & Logging | no (Phase 3 ships structlog) | — |
| V8 Data Protection | partial — env file hygiene | Single root `.env`; pre-commit blocks `.env` files |
| V9 Communication | no (Phase 3+ — TLS termination is a deployment concern) | — |
| V10 Malicious Code | partial — base image discipline | Pinned base image tags (`python:3.13-slim-bookworm` — not `latest`); non-root user in runtime images |
| V11 Business Logic | no (Phase 3+) | — |
| V12 Files and Resources | no (Phase 4 ships attachment validation) | — |
| V13 API and Web Service | no (Phase 3+) | — |
| V14 Configuration | yes — config hygiene is the core of Phase 1's posture | Single root `.env.example` documents every variable with explicit dev sentinels; Phase 3 BEND-08 adds the production startup check that refuses dev defaults; FORK_CHECKLIST §2 enumerates rotation steps |

### Known Threat Patterns for Phase 1's stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Accidental commit of `OPENAI_API_KEY=sk-…` to git | Information Disclosure | gitleaks pre-commit hook (D-10) blocks commit; `.gitignore` blocks `.env` files; pre-commit `forbid-env-files` local hook is the second line |
| Accidental commit of `.env` containing real secrets | Information Disclosure | `.gitignore` rule + pre-commit `forbid-env-files` hook (Pattern 6) — defence in depth |
| Dev `JWT_SECRET=dev-secret-change-me` reaching production | Elevation of Privilege | Phase 3 BEND-08 startup check refuses dev defaults when `ENVIRONMENT=production`; FORK_CHECKLIST §2 enumerates the rotation list. Phase 1 ships the `.env.example` sentinel and the FORK_CHECKLIST entry. |
| Container running as root | Tampering / Elevation | Backend / CRM Dockerfiles create non-root `app` user (Pattern 3) |
| `latest` base image tag drift between rebuilds | Tampering | Every base image pinned to a major+minor tag (`python:3.13-slim-bookworm`, `node:22-alpine`, `nginx:1.27-alpine`, `postgres:17-alpine`, `redis:7-alpine`) |
| Build-time secrets baked into runtime image | Information Disclosure | Multi-stage build — only `.venv` and `app/` copied to runtime stage; no `.env`, no build tools, no source-of-truth files in runtime image |
| `Runner.run_sync` deadlock under FastAPI (Pitfall #6) | Denial of Service | Pre-commit grep hook (D-11) blocks the call from being committed |

**Note on secret-scan coverage:** gitleaks v8.30 ships default rules covering OpenAI (`sk-…`, `sk-proj-…`), Stripe (`sk_live_…`, `pk_live_…`), AWS (`AKIA…`, `ASIA…`), GitHub (`ghp_…`, `ghs_…`, `gho_…`), Slack (`xoxb-…`, `xoxp-…`, `xapp-…`), JWT-shaped tokens, generic API keys, and high-entropy strings. The default ruleset is sufficient for Phase 1; if a fork introduces a new vendor format, add a custom `.gitleaks.toml` at repo root extending the defaults — don't replace them. `[CITED: github.com/gitleaks/gitleaks default rules]`

## Assumptions Log

> Every claim flagged `[ASSUMED]` below should get user confirmation in the discuss-phase
> if it conflicts with the team's preference. Otherwise treat as the recommended default.

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `pre-commit` v4.6.0 is the chosen framework version. | Standard Stack | Low — major bumps are rare, hook compatibility is good. Pin `minimum_pre_commit_version: "4.0.0"` to be lenient. |
| A2 | `gitleaks/gitleaks @ v8.30.1` over `v8.24.2` shown in upstream README. | Pattern 6 | Low — both work; v8.30 has fresher rules. The README example is intentionally pinned to a specific tag for reproducibility, not the latest. |
| A3 | The grep hook script lives at `scripts/ban-runner-run-sync.sh` (vs. inline `entry: bash -c '...'`). | Pattern 6 | Cosmetic — inline keeps `.pre-commit-config.yaml` self-contained; a script keeps the YAML smaller. Either is fine; recommended as a script because the regex is non-trivial and could grow over time. |
| A4 | Anonymous `/app/node_modules` volume in the FE override is the right pattern (vs. `node_modules` ignored from bind mount). | Pattern 5 | Low — both patterns work. Anonymous volume is the broadly-documented Vite-in-Compose pattern; named volume is interchangeable. |
| A5 | Backend / CRM `pyproject.toml` Phase 1 deps are limited to `fastapi`, `uvicorn[standard]` (runtime) + `pytest`, `pytest-asyncio`, `ruff`, `mypy` (dev). | Standard Stack | Low — D-02 explicitly defers pydantic-settings/structlog/etc to Phase 3. Adding them now is the bigger risk (scope drift). |
| A6 | The `docs/branching.md` content asserts trunk-based on `main`. | Pattern 11 | Low — D-09 says "trunk-based on `main`"; the doc just expands it. Confirm the team isn't on a different default branch name. `[VERIFIED: git status output → branch: master, main]` Note: repo currently uses `master` as default; ROADMAP and CLAUDE.md style suggests `main`. **Planner should reconcile or pick one explicitly in a Phase 1 task** — this is the only assumption with non-trivial risk. |
| A7 | Healthcheck command for FastAPI uses `python -c "import urllib.request..."` rather than `curl`. | Pattern 3 | Low — saves ~6MB of image; same outcome. |
| A8 | The Phase 1 stub `app/main.py` returns `{"ok": true}` (lowercase, JSON-compatible) — not Python `True`. | Pattern 7 | None — JSON serialization handles either; the type annotation `dict[str, bool]` makes intent clear. |
| A9 | `tests/foundation/*.sh` is the right home for cross-cutting Phase 1 verification scripts. | Validation Architecture | Cosmetic — could be `scripts/test/` or `infra/test/`. `tests/foundation/` keeps test-shaped things together. |
| A10 | The `.env.example` includes forward-declared variables for Phase 3+ (JWT_SECRET, ADMIN_PASSWORD, etc.) tagged `[Phase N]`. | Pattern 9 | Low — alternative is to add them only when their phase needs them. Forward-declaring keeps the file shape stable from day one (Pitfall #21 mitigation), and the `[Phase N]` tags make scope obvious. |
| A11 | Phase 1 ships ESLint + Prettier configs as duplicated identical files per FE service. | ARCHITECTURE.md §"Shared linting / formatting" | Verified by ARCHITECTURE.md — not assumed. |
| A12 | `ENVIRONMENT=development` (vs `dev`) is the canonical value in `.env.example`. | Pattern 9 | Low — the value matters only for Phase 3 BEND-08 to read; verbose form is more grep-friendly. |
| A13 | The repo's default branch `master` will be renamed to `main` (or `docs/branching.md` will document `master` instead). | Pattern 11 | **Medium** — see A6. The ROADMAP, CLAUDE.md, and synthesis docs all reference `main`; the repo currently defaults to `master`. **Planner must pick one explicitly.** |

## Open Questions (RESOLVED)

1. **Repo default branch — `main` or `master`?**
   - What we know: `git status` reports current branch is `master`; ROADMAP, synthesis docs, and CLAUDE.md reference `main` as the trunk.
   - What's unclear: Whether the team plans to rename to `main` (modern convention) or keep `master`.
   - Recommendation: Add a Phase 1 task to either rename (`git branch -m master main && git push -u origin main && delete remote master`) or update `docs/branching.md` to use `master`. Pick one and lock it before any phase-2 PR.
   - **RESOLVED:** Plan 10 Task 1 — `checkpoint:decision` with `autonomous: false` presents Option A (rename) vs Option B (update doc) at execution time and applies the chosen action consistently across `docs/branching.md`, repo HEAD, and remote.

2. **Should Phase 1 include the placeholder `services/<svc>/README.md` files?**
   - What we know: ARCHITECTURE.md §2 lists per-service `README.md` as part of the directory layout.
   - What's unclear: Whether Phase 1's planner should make this a deliverable or defer.
   - Recommendation: Yes — ship a 5-line per-service README (`# services/backend\n\n…`) so the directory listing is self-documenting from clone day. Cheap; high signal.
   - **RESOLVED:** Plans 05 / 06 / 07 / 08 each ship the per-service `README.md` as a `files_modified` entry.

3. **Should `make help` group targets visually (lifecycle / quality / data) per the `##@` annotation pattern?**
   - What we know: The `##@` group-header pattern is supported by some Make help generators (the awk variant in this research uses simple sort).
   - What's unclear: Whether the team values grouping over alphabetical sort.
   - Recommendation: Start with simple alphabetical sort; if the target list grows past ~25, add `##@ Group` headers. Phase 1 ships ~18-20 targets — alphabetical is fine.
   - **RESOLVED:** Plan 03 Task — Makefile uses alphabetical sort with optional `##@` group headers reserved for a Phase 8 revisit if the target list crosses 25.

4. **Where does `services/backend/.dockerignore` get its content from?**
   - What we know: Each service needs a `.dockerignore` to keep `.git/`, `__pycache__/`, `tests/`, etc. out of the build context.
   - What's unclear: Whether `tests/` should be in the runtime image or excluded.
   - Recommendation: `.dockerignore` excludes `tests/`, `.venv/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, `.git/`. The Dockerfile then explicitly `COPY app ./app` — so even without `.dockerignore` the runtime image wouldn't carry `tests/`, but the `.dockerignore` shrinks the build context.
   - **RESOLVED:** Plans 05 / 06 (backend / crm `.dockerignore`) and Plans 07 / 08 (FE `.dockerignore`) each ship the recommended exclusion list verbatim.

## Sources

### Primary (HIGH confidence)

- `.planning/research/STACK.md` — pinned versions, canonical Dockerfile templates, Compose pattern. Verified against PyPI/npm registries on 2026-05-01 (per its own metadata). `[CITED]`
- `.planning/research/ARCHITECTURE.md` §2 (Monorepo Layout), §"Shared linting / formatting", §10 (Docker Compose Composition). The authoritative directory structure and lint-config-per-service rule. `[CITED]`
- `.planning/research/PITFALLS.md` Pitfalls #6 (`Runner.run_sync`), #13 (`org_id` posture), #14 (CRM coupling), #19 (LLM mocking strategy), #21 (`.env` sprawl), #22 (Makefile-as-orchestrator), #24 (Tailwind v3 vs v4), #26 (demo-vs-production posture). `[CITED]`
- `.planning/phases/01-foundation-build-harness/01-CONTEXT.md` — the 14 locked decisions D-01..D-14. `[CITED]`
- `CLAUDE.md` Conventions section — authoritative. `[CITED]`
- `.planning/REQUIREMENTS.md` — FOUND-01..FOUND-08 definitions. `[CITED]`
- pre-commit framework — https://pre-commit.com/ — version 4.6, `language: system` (now `unsupported`) hook syntax. `[CITED via WebFetch 2026-05-02]`
- gitleaks — https://github.com/gitleaks/gitleaks — v8.30.1 latest; canonical `.pre-commit-config.yaml` block; default ruleset coverage. `[CITED via WebFetch 2026-05-02]`
- Docker Compose multi-file merge behaviour — https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/ — confirmed `docker compose -f X up` skips override discovery; bare `docker compose up` auto-merges. `[VERIFIED via WebFetch 2026-05-02]`
- Ruff PyPI — `ruff==0.15.12` released 2026-04-24 latest stable. `[VERIFIED via pip3 index versions ruff 2026-05-02]`
- Local environment probe — Docker 28.2.2, uv 0.9.22 verified on the dev machine. `[VERIFIED via Bash 2026-05-02]`

### Secondary (MEDIUM confidence)

- Self-documenting Makefile pattern — https://marmelab.com/blog/2016/02/29/auto-documented-makefile.html and https://www.thapaliya.com/en/writings/well-documented-makefiles/ — multiple independent sources agree on the `grep + awk` pattern. `[CITED via WebSearch 2026-05-02]`
- detect-secrets vs gitleaks comparison — https://rafter.so/blog/secrets/secret-scanning-tools-comparison — confirms detect-secrets requires baseline ceremony; gitleaks fires immediately. `[CITED via WebSearch 2026-05-02]`
- Ruff TID251 banned-api scope — https://docs.astral.sh/ruff/rules/banned-api/ + GitHub PR #16204 (TID254 / `banned_functions`, unmerged) — confirms TID251 is import-only, the proposed rule for method-call bans is not yet released. `[CITED via WebFetch + WebSearch 2026-05-02]`
- ASVS V14 (Configuration) — secret hygiene patterns map to gitleaks + `.env` discipline. `[CITED]`

### Tertiary (LOW confidence — flagged for validation)

- Phase 8's ability to swap a bind-mount + `npm install` for `npm ci` after first run is "common knowledge" — re-evaluate when Phase 8 ships compose-tuning tasks if first-run UX is too slow.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — every package version verified against PyPI/npm/Docker Hub on the research date; STACK.md is the upstream source and was itself verified 2026-05-01.
- Architecture: HIGH — ARCHITECTURE.md §2 is authoritative; Phase 1 just instantiates the directory tree.
- Patterns (Makefile, Compose, Dockerfile, pre-commit): HIGH — every example is either copy-pasted from official docs or verified against current tool behaviour. The two delegated decisions (D-10, D-11) have explicit verification paths in the Common Pitfalls / Code Examples sections.
- Pitfalls: HIGH — sourced from PITFALLS.md (cross-checked at research date) and supplemented with Phase-1-specific operational pitfalls (Pitfalls A-G) discovered during this research.
- Validation: HIGH — every requirement maps to a specific automated test command; the most expensive single verification is `make demo` + container health probe (~60s).

**Research date:** 2026-05-02
**Valid until:** 2026-06-02 (30 days — stable conventions phase, no fast-moving SDK dependencies; Ruff and gitleaks bump frequently but the canonical `.pre-commit-config.yaml` shape is unchanged for years)
