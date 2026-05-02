# Phase 1: Foundation & Build Harness - Pattern Map

**Mapped:** 2026-05-02
**Files analyzed:** 56 (12 root config + 7 docs/test-infra + 14 backend + 14 crm + 14 user-frontend + 14 admin-frontend, accounting for shared shapes)
**Analogs found:** 0 in-repo (greenfield) / 56 — every file maps to RESEARCH.md patterns or external upstream analogs

---

## Greenfield Constraint

This is a **greenfield repository.** A `find` over the working directory confirmed no source files exist beyond:

- `CLAUDE.md` — project instructions (read-only)
- `PROJECT_KICKOFF.md` — kickoff brief (read-only)
- `api_products_maslotom.py` — reference parser, untouched by Phase 1 (Phase 2 reads it)
- `.planning/` — GSD-managed; Phase 1 reads but never writes
- `.claude/` — Claude tooling; not modified by Phase 1
- `.git/` — VCS state

There are **no existing in-repo analog files.** Every Phase 1 deliverable is therefore mapped to:

1. **`RESEARCH.md` Pattern N** — primary source (RESEARCH §"Pattern 1" .. §"Pattern 11" carry copy-pasteable code)
2. **External / upstream analog** — the canonical upstream artifact this is a slimmed-down version of (e.g., `astral-sh/uv` Dockerfile examples, Tailwind v3/v4 docs, gitleaks pre-commit README, OpenAI `customer-support` ChatKit sample for FE shape — Phase 1 explicitly does NOT pre-fork it; it ships blank Vite shells as a placeholder until Phase 7 forks them)
3. **`STACK.md` Containerisation block** — STACK.md `§Backend Dockerfile`, `§Frontend Dockerfile`, `§docker-compose.yml` are the upstream of RESEARCH.md's patterns

**Confidence levels:**

- **HIGH** — RESEARCH.md ships copy-pasteable code; executor pastes and adjusts service name only.
- **MEDIUM** — RESEARCH.md ships the skeleton (e.g., `pyproject.toml` `[project]` block) but the lint/test config stanzas (`[tool.ruff]`, `[tool.pytest.ini_options]`, `[tool.mypy]`) are not in RESEARCH and must be composed from STACK.md tool versions + ARCHITECTURE.md "identical-but-duplicated" guidance.
- **LOW** — No analog at all; executor composes from primitives. (Almost no Phase 1 file falls here — see "No Analog Found" section.)

---

## File Classification

> Role taxonomy expanded for a config-heavy phase: **config / build / runtime / hook / docs / test / infra**.
> "Data flow" reframed for build-time tooling: **build-time / boot-time / commit-time / dev-loop / test-loop**.

### Root-level files

| File | Role | Data Flow | Closest Analog | Match Quality | Confidence |
|------|------|-----------|----------------|---------------|------------|
| `Makefile` | build (orchestrator) | dev-loop / boot-time | RESEARCH §Pattern 1 + §Pattern 2 (full target catalog) | exact (copy-paste with service-name fill-in) | HIGH |
| `docker-compose.yml` | config (orchestrator) | boot-time | RESEARCH §Pattern 5 (base file) + STACK.md §docker-compose.yml | exact | HIGH |
| `docker-compose.override.yml` | config (orchestrator dev overlay) | dev-loop | RESEARCH §Pattern 5 (override file) | exact | HIGH |
| `.env.example` | config (env contract) | boot-time | RESEARCH §Pattern 9 (full template with [Phase N] tags) | exact | HIGH |
| `.pre-commit-config.yaml` | hook (config) | commit-time | RESEARCH §Pattern 6 (full YAML) | exact | HIGH |
| `.gitignore` | config (VCS hygiene) | commit-time | RESEARCH §Pattern 10 | exact | HIGH |
| `.editorconfig` | config (editor hygiene) | dev-loop | RESEARCH §Pattern 10 | exact | HIGH |
| `FORK_CHECKLIST.md` | docs (fork operator) | post-fork | RESEARCH §Pattern 11 (FORK_CHECKLIST skeleton, 5 sections) | exact-skeleton | HIGH |
| `README.md` (root) | docs (quick-start) | first-clone | none in research; standard "clone → `make demo`" shape | role-match | MEDIUM |

**Note on `README.md`:** RESEARCH.md does not ship a literal README.md template, but mentions its content several times (Common Pitfalls A, D, E reference "Document in `README.md`: ..."). Executor composes a 30-50 line file: project name, `make demo` quick-start, host prerequisites (Docker + pre-commit + git), expected first-boot time (~30-60s), pointer to `FORK_CHECKLIST.md` for forks, link to `docs/branching.md`.

### Documentation files

| File | Role | Data Flow | Closest Analog | Match Quality | Confidence |
|------|------|-----------|----------------|---------------|------------|
| `docs/branching.md` | docs (process) | dev-loop | RESEARCH §Pattern 11 (full markdown body) | exact | HIGH |
| `docs/adr/0001-org-id-convention.md` | docs (ADR) | post-Phase-3 reference | RESEARCH §Pattern 11 (full ADR with column shape, defaults, migration pattern) | exact | HIGH |
| `docs/testing/llm-mocking.md` | docs (strategy) | post-Phase-5/8 reference | RESEARCH §Pattern 11 (4-layer strategy, "what `make test` runs in v1" section) | exact | HIGH |

### Hook helper

| File | Role | Data Flow | Closest Analog | Match Quality | Confidence |
|------|------|-----------|----------------|---------------|------------|
| `scripts/ban-runner-run-sync.sh` | hook (helper) | commit-time | RESEARCH §Pattern 6 (full bash) | exact | HIGH |

### Foundation test fixtures (Wave 0 verification — `tests/foundation/`)

| File | Role | Data Flow | Closest Analog | Match Quality | Confidence |
|------|------|-----------|----------------|---------------|------------|
| `tests/foundation/test_precommit_ruff.sh` | test (fixture) | test-loop | RESEARCH §Code Examples ("Verifying a Ruff violation is blocked") | exact-recipe | HIGH |
| `tests/foundation/test_precommit_prettier.sh` | test (fixture) | test-loop | RESEARCH §Code Examples ("Verifying a Prettier violation is blocked (FE)") | exact-recipe | HIGH |
| `tests/foundation/test_precommit_secret.sh` | test (fixture, D-10) | test-loop | RESEARCH §Code Examples ("Verifying the secret-scan hook fires (D-10)") | exact-recipe | HIGH |
| `tests/foundation/test_precommit_run_sync_ban.sh` | test (fixture, D-11) | test-loop | RESEARCH §Code Examples ("Verifying the `Runner.run_sync` ban fires (D-11)") | exact-recipe | HIGH |
| `tests/foundation/test_demo_health.sh` | test (integration) | test-loop | RESEARCH §Code Examples ("Verifying the demo (Phase 1 acceptance test command)") + RESEARCH §Validation Architecture FOUND-08a row | exact-recipe | HIGH |

### Per-service Python files (`services/backend/` + `services/crm/` — identical shape)

| File | Role | Data Flow | Closest Analog | Match Quality | Confidence |
|------|------|-----------|----------------|---------------|------------|
| `services/<svc>/pyproject.toml` | config (Python) | build-time | RESEARCH §Standard Stack "Phase 1 deps backend example" + STACK.md §Backend pyproject.toml | role-match (deps shown; tool stanzas must be composed) | MEDIUM |
| `services/<svc>/Dockerfile` | build (image) | build-time | RESEARCH §Pattern 3 (full multi-stage Dockerfile) + STACK.md §Backend Dockerfile | exact | HIGH |
| `services/<svc>/.dockerignore` | config (build context) | build-time | RESEARCH §Open Question 4 ("excludes `tests/`, `.venv/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, `.git/`") | role-match (content listed but no literal file in RESEARCH) | MEDIUM |
| `services/<svc>/app/__init__.py` | runtime (package marker) | boot-time | empty file convention | trivial | HIGH |
| `services/<svc>/app/main.py` | runtime (FastAPI stub) | boot-time | RESEARCH §Pattern 7 (full file) | exact | HIGH |
| `services/<svc>/tests/__init__.py` | test (package marker) | test-loop | empty file convention | trivial | HIGH |
| `services/<svc>/tests/test_health.py` | test (smoke) | test-loop | RESEARCH §Pattern 7 (full file) | exact | HIGH |
| `services/<svc>/tests/conftest.py` | test (placeholder) | test-loop | RESEARCH §Wave 0 Gaps row ("empty placeholder for Phase 3+ shared fixtures") | role-match (empty by design) | HIGH |
| `services/<svc>/README.md` | docs (per-service) | first-clone | RESEARCH §Open Question 2 ("5-line per-service README") | role-match | MEDIUM |

### Per-service Frontend files (`services/user-frontend/` — Tailwind 3.4)

| File | Role | Data Flow | Closest Analog | Match Quality | Confidence |
|------|------|-----------|----------------|---------------|------------|
| `services/user-frontend/package.json` | config (JS) | build-time | RESEARCH §Standard Stack "FE Phase 1 deps user-frontend" | exact | HIGH |
| `services/user-frontend/Dockerfile` | build (image) | build-time | RESEARCH §Pattern 4 (full Vite→nginx multi-stage) + STACK.md §Frontend Dockerfile | exact | HIGH |
| `services/user-frontend/nginx.conf` | config (runtime serve) | boot-time | RESEARCH §Pattern 4 (SPA fallback nginx.conf) | exact | HIGH |
| `services/user-frontend/.dockerignore` | config (build context) | build-time | analogous to backend `.dockerignore` (excludes `node_modules/`, `dist/`, `.vite/`, `.git/`, `.env*`) | role-match | MEDIUM |
| `services/user-frontend/vite.config.ts` | config (bundler) | build-time, dev-loop | Vite + `@vitejs/plugin-react-swc` standard template (upstream Vite docs); NOT in RESEARCH literally | role-match (config tool listed, not file) | MEDIUM |
| `services/user-frontend/tsconfig.json` | config (TS) | build-time | OpenAI `customer-support` sample tsconfig (upstream); standard React 19 + Vite TS config; NOT in RESEARCH literally | role-match | MEDIUM |
| `services/user-frontend/tailwind.config.js` | config (styling) | build-time | RESEARCH §Pattern 8 (full v3 JS config) | exact | HIGH |
| `services/user-frontend/postcss.config.js` | config (CSS pipeline) | build-time | Tailwind v3 standard PostCSS config (upstream Tailwind docs) — NOT in RESEARCH literally | role-match | MEDIUM |
| `services/user-frontend/.eslintrc.cjs` (or `eslint.config.js`) | config (lint) | commit-time, dev-loop | ARCHITECTURE.md §"Shared linting / formatting" — identical-but-duplicated per FE service. Standard React 19 + TS ESLint flat config (`eslint@9` is flat-config-by-default) | role-match | MEDIUM |
| `services/user-frontend/.prettierrc.json` | config (format) | commit-time, dev-loop | RESEARCH §Pattern 6 references prettier@3.3.3; standard `.prettierrc.json` shape | role-match | MEDIUM |
| `services/user-frontend/index.html` | runtime (entry) | boot-time | Vite default `index.html` template | role-match | MEDIUM |
| `services/user-frontend/src/main.tsx` | runtime (React entry) | boot-time | RESEARCH §Pattern 8 (full file) | exact | HIGH |
| `services/user-frontend/src/App.tsx` | runtime (placeholder page) | boot-time | RESEARCH §Pattern 8 (full file with "AgentKit — User" copy) | exact | HIGH |
| `services/user-frontend/src/index.css` | runtime (Tailwind v3 directives) | boot-time | RESEARCH §Pattern 8 (`@tailwind base; @tailwind components; @tailwind utilities;`) | exact | HIGH |
| `services/user-frontend/README.md` | docs (per-service) | first-clone | RESEARCH §Open Question 2 (5-line stub) | role-match | MEDIUM |

### Per-service Frontend files (`services/admin-frontend/` — Tailwind 4)

> Diverges from `user-frontend/` at exactly 4 files: `package.json` (Tailwind 4 deps), `tailwind.config.js` is replaced by CSS-first `@theme`, `postcss.config.js` uses `@tailwindcss/postcss`, and `src/index.css` uses `@import "tailwindcss";`. Every other file follows the user-frontend shape.

| File | Role | Data Flow | Closest Analog | Match Quality | Confidence |
|------|------|-----------|----------------|---------------|------------|
| `services/admin-frontend/package.json` | config (JS) | build-time | RESEARCH §Standard Stack ("admin-frontend `package.json`: identical except `\"tailwindcss\": \"^4.2.0\"` and `\"@tailwindcss/postcss\": \"^4.2.0\"`") | exact-modulo-deps | HIGH |
| `services/admin-frontend/Dockerfile` | build (image) | build-time | RESEARCH §Pattern 4 (identical to user-frontend) | exact | HIGH |
| `services/admin-frontend/nginx.conf` | config (runtime serve) | boot-time | RESEARCH §Pattern 4 (identical to user-frontend) | exact | HIGH |
| `services/admin-frontend/.dockerignore` | config (build context) | build-time | identical to user-frontend `.dockerignore` | role-match | MEDIUM |
| `services/admin-frontend/vite.config.ts` | config (bundler) | build-time, dev-loop | Vite + `@vitejs/plugin-react-swc` + `@tailwindcss/vite` (v4) per Tailwind v4 docs | role-match | MEDIUM |
| `services/admin-frontend/tsconfig.json` | config (TS) | build-time | TailAdmin tsconfig (upstream) — NOT pre-forked in Phase 1; standard React 19 + Vite TS config | role-match | MEDIUM |
| `services/admin-frontend/postcss.config.js` | config (CSS pipeline) | build-time | RESEARCH §Standard Stack mentions `@tailwindcss/postcss` for v4. NOT literal in RESEARCH; Tailwind v4 docs canonical | role-match | MEDIUM |
| `services/admin-frontend/.eslintrc.cjs` (or `eslint.config.js`) | config (lint) | commit-time, dev-loop | identical to user-frontend (per ARCHITECTURE.md "identical-but-duplicated") | role-match | MEDIUM |
| `services/admin-frontend/.prettierrc.json` | config (format) | commit-time, dev-loop | identical to user-frontend | role-match | MEDIUM |
| `services/admin-frontend/index.html` | runtime (entry) | boot-time | Vite default | role-match | MEDIUM |
| `services/admin-frontend/src/main.tsx` | runtime (React entry) | boot-time | RESEARCH §Pattern 8 user-frontend `main.tsx` (identical) | exact | HIGH |
| `services/admin-frontend/src/App.tsx` | runtime (placeholder page) | boot-time | RESEARCH §Pattern 8 user-frontend `App.tsx` template — change copy to "AgentKit — Admin" | exact-modulo-copy | HIGH |
| `services/admin-frontend/src/index.css` | runtime (Tailwind v4 import) | boot-time | RESEARCH §Pattern 8 (`@import "tailwindcss";` admin v4 variant) | exact | HIGH |
| `services/admin-frontend/README.md` | docs (per-service) | first-clone | identical to user-frontend stub | role-match | MEDIUM |

### Infra placeholder

| File | Role | Data Flow | Closest Analog | Match Quality | Confidence |
|------|------|-----------|----------------|---------------|------------|
| `infra/.gitkeep` (or `infra/README.md`) | infra (placeholder) | post-Phase-8 | ARCHITECTURE.md §2 lists `infra/`; RESEARCH §Recommended Project Structure does NOT list a Phase 1 infra file but the directory must exist (Phase 8 fills with prometheus.yml + grafana provisioning) | role-match (directory must exist; choose `.gitkeep` or 1-line README) | MEDIUM |

---

## Pattern Assignments

### Group A — Root build/orchestration (Makefile, Compose, .env)

#### `Makefile` (build, dev-loop / boot-time)

**Analog source:** RESEARCH.md §Pattern 1 (lines 334–370) for `make help`; §Pattern 2 (lines 372–492) for the full target catalog including `##@ Lifecycle`, `##@ Quality`, `##@ Data` groupings.

**Help-target excerpt to copy verbatim** (RESEARCH §Pattern 1):

```makefile
.DEFAULT_GOAL := help
.PHONY: help
help: ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-22s\033[0m %s\n", $$1, $$2}'
```

**Lifecycle targets to copy** (RESEARCH §Pattern 2):

```makefile
##@ Lifecycle
.PHONY: help demo dev up down build logs ps clean fresh

demo: ## Build + start the stack in demo mode (production-shape; no mounts)
	docker compose -f docker-compose.yml up -d --build

dev: ## Start the stack with hot-reload (auto-merges docker-compose.override.yml)
	docker compose up -d --build

# ... (up, down, build, logs, ps, clean, fresh — RESEARCH §Pattern 2 lines 388–406)
```

**Quality + per-service delegation** (RESEARCH §Pattern 2 lines 408–465):

- 4 services × 3 actions (lint / fmt / test) = 12 per-service targets
- Aggregate targets `lint`, `fmt`, `test`, `test-unit`, `test-integration`, `e2e`
- Placeholder targets exit 0 with `@echo "[Phase 1] Placeholder — implementation lands in Phase X"` for `test-user-frontend`, `test-admin-frontend`, `test-integration`, `e2e`, `migrate*`, `seed*`

**Critical flags to preserve:**

- `docker compose exec -T <svc> <cmd>` — `-T` is mandatory (RESEARCH §Pitfall B). Hangs in non-TTY contexts without it.
- `make demo` MUST use `docker compose -f docker-compose.yml up` (skips override auto-merge); `make dev` uses bare `docker compose up` (auto-merges override). RESEARCH §Pattern 2 line 489–490.
- Add `SHELL := /bin/bash` near top (RESEARCH §Pitfall G) — Make defaults to `/bin/sh`/dash on minimal containers, breaking `[[`-style recipes.

**`.PHONY` discipline:** Every target listed in a `.PHONY:` line. Aggregate `.PHONY` declarations grouped per `##@` block to keep readable.

**Target count check (D-06):** 18-20 root-level documented targets — count by counting `## ` per-line comments. RESEARCH §Validation FOUND-08b sets the gate at `count >= 18`.

---

#### `docker-compose.yml` (config, boot-time)

**Analog source:** RESEARCH.md §Pattern 5 (lines 600–671) — verbatim. Cross-checked against STACK.md §docker-compose.yml.

**Excerpt — service definitions** (RESEARCH §Pattern 5 lines 606–671):

```yaml
# Compose Spec — no `version:` key (deprecated since 2023)
services:
  postgres:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: ${POSTGRES_DB}
    volumes: [pg_data:/var/lib/postgresql/data]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER}"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 30s   # Pitfall E: bumped from RESEARCH §Pattern 5's 10s — slow laptops + cold initdb can exceed 10s; Plan 09 ships 30s

  redis:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

  backend:
    build: { context: ./services/backend, dockerfile: Dockerfile }
    env_file: .env
    depends_on:
      postgres: { condition: service_healthy }
      redis:    { condition: service_started }
    ports: ["8000:8000"]

  crm:
    build: { context: ./services/crm, dockerfile: Dockerfile }
    env_file: .env
    depends_on:
      postgres: { condition: service_healthy }
    ports: ["8001:8000"]      # External 8001, internal 8000 — RESEARCH §Pattern 3 line 539

  user-frontend:
    build: { context: ./services/user-frontend, dockerfile: Dockerfile }
    depends_on: { backend: { condition: service_started } }
    ports: ["5173:80"]

  admin-frontend:
    build: { context: ./services/admin-frontend, dockerfile: Dockerfile }
    depends_on: { backend: { condition: service_started } }
    ports: ["5174:80"]

volumes:
  pg_data:
```

**Critical do-NOTs** (RESEARCH §Anti-Patterns):

- NO `version:` key at top.
- NO per-service `.env` (every service uses `env_file: .env` from repo root).
- Postgres `start_period: 10s` is RESEARCH default; consider bumping to `30s` per RESEARCH §Pitfall E (slow laptops, initdb cost).

---

#### `docker-compose.override.yml` (config, dev-loop)

**Analog source:** RESEARCH.md §Pattern 5 (lines 675–716) — verbatim.

**Excerpt — backend dev mounts + reload** (RESEARCH §Pattern 5 lines 677–686):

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
```

**Excerpt — FE dev (Vite, not nginx)** (RESEARCH §Pattern 5 lines 697–705):

```yaml
  user-frontend:
    image: node:22-alpine            # Override: dev runs Vite, not nginx
    working_dir: /app
    volumes:
      - ./services/user-frontend:/app
      - /app/node_modules            # Anonymous volume preserves container's node_modules
    command: ["sh", "-c", "npm install && npm run dev -- --host 0.0.0.0 --port 5173"]
    ports:
      - "5173:5173"                  # Override published port (Vite dev server)
```

**Critical pattern:** the anonymous `/app/node_modules` volume MUST come after the bind-mount line. Without it, the host's empty `node_modules` shadows the container's installed deps (RESEARCH §Pitfall D, §Pattern 5 line 720).

---

#### `.env.example` (config, boot-time)

**Analog source:** RESEARCH.md §Pattern 9 (lines 953–1022) — verbatim full file.

**Critical structural rule:** every variable group is preceded by a `[Phase N]` tag in the comment header so Phase 1 readers see what's live (Postgres, Redis env) vs. forward-declared (everything else). RESEARCH §Pattern 9 lines 1025–1027.

**Dev sentinel pattern (RESEARCH §Pattern 9 line 1026):** `dev-change-me`, `admin-change-me`, `sk-REPLACE-ME`, `domain_pk_local_dev`. Phase 3 BEND-08 will read these as "dev" and refuse production boot — Phase 1 ships the sentinels in this file.

---

### Group B — Pre-commit hooks

#### `.pre-commit-config.yaml` (hook, commit-time)

**Analog source:** RESEARCH.md §Pattern 6 (lines 728–818) — verbatim full file.

**Hook inventory the executor must preserve unchanged:**

| Hook | Repo / rev | Files glob | Notes |
|------|------------|-----------|-------|
| `pre-commit-hooks` stock hygiene | `pre-commit/pre-commit-hooks v5.0.0` | varies (see RESEARCH lines 740–751) | trailing-whitespace, EOF, merge-conflict, `--maxkb=500` for large files |
| `forbid-env-files` | local | `^(\.env(\.[^.]+)?\|services/.*/\.env(\.[^.]+)?)$` | RESEARCH lines 754–761 — defence-in-depth above `.gitignore` |
| `ruff` + `ruff-format` | `astral-sh/ruff-pre-commit v0.15.12` | `^services/(backend\|crm)/.*\.py$` | `args: [--fix, --exit-non-zero-on-fix]` — RESEARCH §Pitfall C |
| `prettier` | `pre-commit/mirrors-prettier v4.0.0-alpha.8` | `^services/(user-frontend\|admin-frontend)/src/.*\.(ts\|tsx\|js\|jsx\|css\|json\|md)$` | `additional_dependencies: [prettier@3.3.3]` |
| `eslint-user-frontend` / `eslint-admin-frontend` | local | `^services/<fe>/src/.*\.(ts\|tsx)$` | `entry: bash -c 'docker compose exec -T <fe> npm run lint'` — RESEARCH §Pitfall A applies |
| `gitleaks` | `gitleaks/gitleaks v8.30.1` | (no files glob — gitleaks scans staged diff itself) | D-10 resolution, default rule set covers OpenAI/Stripe/AWS/GitHub/Slack/JWT |
| `ban-runner-run-sync` | local | `^services/.*\.py$` | `entry: scripts/ban-runner-run-sync.sh`, D-11 resolution |

**Anti-pattern to forbid (RESEARCH §Anti-Patterns line 1496):** mypy in pre-commit. Mypy is too slow (multi-second startup); it lives in `make lint-backend` only.

---

#### `scripts/ban-runner-run-sync.sh` (hook helper, commit-time)

**Analog source:** RESEARCH.md §Pattern 6 (lines 822–842) — verbatim full bash.

**Required executable bit:** `chmod +x scripts/ban-runner-run-sync.sh` (RESEARCH line 844).

**Excerpt:**

```bash
#!/usr/bin/env bash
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

---

### Group C — Per-service backend & CRM (Python)

> Backend and CRM are **identical-but-duplicated** in Phase 1 (per ARCHITECTURE.md §"Shared linting / formatting" + RESEARCH §Standard Stack line 105 / line 181). The only divergence: package name in `pyproject.toml` (`agentkit-backend` vs `agentkit-crm`) and the per-service README content.

#### `services/<svc>/Dockerfile` (build, build-time)

**Analog source:** RESEARCH.md §Pattern 3 (lines 500–532) — verbatim.

**Excerpt to copy:**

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

**Identical for CRM** — both services expose 8000 internally; Compose remaps to 8001 externally for CRM (RESEARCH §Pattern 3 line 539).

**Don't-hand-roll (RESEARCH §Don't Hand-Roll):**
- Use the `python -c "import urllib.request..."` healthcheck — NOT `curl --fail` (saves ~6MB image bloat from `apt-get install curl`).

---

#### `services/<svc>/pyproject.toml` (config, build-time)

**Analog source for `[project]` block:** RESEARCH.md §Standard Stack lines 162–177.

**Phase 1 minimum dependencies — verbatim (RESEARCH §Standard Stack line 165–177):**

```toml
[project]
name = "agentkit-backend"          # or "agentkit-crm"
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

**Critical D-02 anti-pattern (RESEARCH §Anti-Patterns line 1492):** DO NOT add `pydantic-settings`, `structlog`, `prometheus-fastapi-instrumentator`, `sqlalchemy`, `asyncpg`, `alembic`, `argon2-cffi`, `PyJWT`, `redis`, `httpx`, `openai`, `openai-chatkit`, `openai-agents` to Phase 1. Those land in Phase 2/3/4/5 when their consumer code lands.

**Tool stanzas (`[tool.ruff]`, `[tool.mypy]`, `[tool.pytest.ini_options]`) — NOT in RESEARCH literally; executor must compose:**

- `[tool.ruff]` — pin same Ruff version as pre-commit (`==0.15.12`) per RESEARCH §Pitfall F. Standard `target-version = "py313"`, `line-length = 100`. Lint rule selection should be conservative for Phase 1 (`select = ["E", "F", "I", "UP", "B"]`); broaden in later phases.
- `[tool.mypy]` — `python_version = "3.13"`, `strict = true`. Phase 1 has only `app/main.py` so strict is cheap.
- `[tool.pytest.ini_options]` — `asyncio_mode = "auto"` (RESEARCH §Validation Architecture references `pytest-asyncio` mode `auto`); `testpaths = ["tests"]`.

**Confidence MEDIUM** for these stanzas — composed from STACK.md tool versions + the Pitfall F lockstep rule.

---

#### `services/<svc>/app/main.py` (runtime, boot-time)

**Analog source:** RESEARCH.md §Pattern 7 (lines 850–867) — verbatim.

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

**For CRM:** title becomes `"AgentKit CRM (Phase 1 stub)"`. The route shape is identical so the Dockerfile HEALTHCHECK works for both.

---

#### `services/<svc>/tests/test_health.py` (test, test-loop)

**Analog source:** RESEARCH.md §Pattern 7 (lines 872–882) — verbatim.

```python
from fastapi.testclient import TestClient

from app.main import app


def test_health_returns_ok() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"ok": True}
```

**Note (RESEARCH line 885):** `TestClient` requires `httpx` transitively; FastAPI 0.136 includes it as an extras dep — no explicit add to `pyproject.toml` needed.

---

#### `services/<svc>/tests/conftest.py` (test, test-loop)

**Analog source:** RESEARCH.md §Wave 0 Gaps line 1791 ("`services/backend/tests/conftest.py` — empty (placeholder for Phase 3+ shared fixtures)").

**Content:** empty file or single-line module docstring. Phase 3+ fills with shared fixtures.

---

#### `services/<svc>/.dockerignore` (config, build-time)

**Analog source:** RESEARCH.md §Open Question 4 line 1877.

**Content (composed; not literal in RESEARCH):**

```gitignore
.git/
.venv/
__pycache__/
*.pyc
.pytest_cache/
.mypy_cache/
.ruff_cache/
tests/
README.md
.env
.env.*
.dockerignore
Dockerfile
```

**Confidence MEDIUM** — content list is from RESEARCH §Open Question 4; literal file is not in RESEARCH.

---

#### `services/<svc>/README.md` (docs, first-clone)

**Analog source:** RESEARCH.md §Open Question 2 line 1867 ("ship a 5-line per-service README").

**Content (composed):**

```markdown
# services/backend

Phase 1 stub. Real implementation lands in Phase 3 (BEND-01..BEND-08).

- See repo root `README.md` for `make demo` / `make dev` quick-start.
- See `.planning/ROADMAP.md` §Phase 3 for the planned implementation.
```

(Mirror for `services/crm/README.md`, `services/user-frontend/README.md`, `services/admin-frontend/README.md`.)

---

### Group D — Per-service frontend (Vite + React + TS + Tailwind)

> User-frontend and admin-frontend share **identical-but-duplicated** Dockerfile, `nginx.conf`, ESLint, Prettier configs (per ARCHITECTURE.md §"Shared linting / formatting"). They diverge only on Tailwind major version, the corresponding PostCSS plugin, the `package.json` deps, and the placeholder copy in `App.tsx`.

#### `services/<fe>/Dockerfile` (build, build-time)

**Analog source:** RESEARCH.md §Pattern 4 (lines 547–562) — verbatim.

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

---

#### `services/<fe>/nginx.conf` (config, boot-time)

**Analog source:** RESEARCH.md §Pattern 4 (lines 567–591) — verbatim.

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
}
```

The `proxy_pass` block is left commented per RESEARCH lines 580–589 — Phase 7 uncomments and adapts.

---

#### `services/user-frontend/package.json` (config, build-time)

**Analog source:** RESEARCH.md §Standard Stack lines 185–215 — verbatim.

**Tailwind v3 deps to preserve unchanged:**

```json
"tailwindcss": "^3.4.13",
"autoprefixer": "^10.4.20",
"postcss": "^8.4.47",
```

**Scripts the Makefile depends on:**

```json
"scripts": {
  "dev": "vite",
  "build": "vite build",
  "preview": "vite preview",
  "lint": "eslint src --max-warnings 0",
  "fmt": "prettier --write src"
}
```

`make lint-user-frontend` will call `npm run lint`; `make fmt-user-frontend` will call `npm run fmt` (RESEARCH §Pattern 2 lines 425, 438).

---

#### `services/admin-frontend/package.json` (config, build-time)

**Analog source:** RESEARCH.md §Standard Stack line 218 ("admin-frontend `package.json`: identical except `\"tailwindcss\": \"^4.2.0\"` and `\"@tailwindcss/postcss\": \"^4.2.0\"` (replaces `tailwindcss` direct + `autoprefixer` since v4 doesn't need autoprefixer in the standard pipeline)").

**Tailwind v4 deps that replace v3:**

```json
"tailwindcss": "^4.2.0",
"@tailwindcss/postcss": "^4.2.0"
// REMOVE: autoprefixer  (v4 doesn't need it in the standard pipeline)
```

Everything else (React, Vite, ESLint, Prettier, TS, scripts) is identical to user-frontend.

---

#### `services/user-frontend/tailwind.config.js` (config, build-time)

**Analog source:** RESEARCH.md §Pattern 8 lines 933–940 — verbatim Tailwind v3 JS config.

```js
/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: { extend: {} },
  plugins: [],
};
```

**Admin-frontend has NO `tailwind.config.js`** — Tailwind v4 is CSS-first. The equivalent lives inside `src/index.css` as `@theme` blocks (RESEARCH §Pattern 8 line 944–946).

---

#### `services/<fe>/src/index.css` (runtime, boot-time)

**Analog sources:** RESEARCH.md §Pattern 8.

- **user-frontend (Tailwind v3)** — RESEARCH lines 925–928:
  ```css
  @tailwind base;
  @tailwind components;
  @tailwind utilities;
  ```

- **admin-frontend (Tailwind v4)** — RESEARCH lines 944–946:
  ```css
  @import "tailwindcss";
  /* v4 prefers @theme blocks for design tokens; default theme is fine for the Phase 1 stub. */
  ```

---

#### `services/<fe>/src/main.tsx` (runtime, boot-time)

**Analog source:** RESEARCH.md §Pattern 8 lines 893–903 — verbatim, identical for both FEs.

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

---

#### `services/<fe>/src/App.tsx` (runtime, boot-time)

**Analog source:** RESEARCH.md §Pattern 8 lines 908–921 — verbatim user-frontend; copy-modified for admin.

**user-frontend:**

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

**admin-frontend:** identical structure; replace `"AgentKit — User"` → `"AgentKit — Admin"` and `"Phase 7 (UFE-01)"` → `"Phase 7 (AFE-01)"`. (Confirmed against D-03 wording in CONTEXT.md.)

---

#### `services/<fe>/.eslintrc.cjs` / `.prettierrc.json` / `tsconfig.json` / `vite.config.ts` / `index.html` / `postcss.config.js` (config — composed)

**Analog source:** Not literal in RESEARCH.md. ARCHITECTURE.md §"Shared linting / formatting" mandates **identical-but-duplicated** per FE service.

**Composition guidance:**

- **`tsconfig.json`** — start from Vite's `react-ts` template tsconfig (`@vitejs/create-vite` default for React+TS projects). Strict mode on. Module resolution `bundler`. Same shape both FEs.
- **`vite.config.ts`** — minimal: `defineConfig({ plugins: [react()] })` for user-frontend (with `@vitejs/plugin-react-swc`). For admin-frontend add Tailwind v4 Vite plugin if executor chooses Vite-plugin pipeline over PostCSS pipeline (Tailwind v4 supports both; `@tailwindcss/postcss` is what RESEARCH names — keep PostCSS for symmetry with user-frontend).
- **ESLint config** — `eslint@9` ships flat config by default. `eslint.config.js` shape with `@typescript-eslint`, `eslint-plugin-react-hooks`, `eslint-plugin-react-refresh`. RESEARCH §Standard Stack lines 208–212 lists the exact peer deps.
- **`.prettierrc.json`** — minimal: `{ "singleQuote": true, "trailingComma": "all", "printWidth": 100 }` aligned with what Ruff defaults produce on the Python side for cross-service consistency.
- **`index.html`** — Vite default; `<div id="root"></div>` and `<script type="module" src="/src/main.tsx">`. Title differs per FE (`AgentKit — User` vs `AgentKit — Admin`).
- **`postcss.config.js`** — user-frontend (v3): `module.exports = { plugins: { tailwindcss: {}, autoprefixer: {} } }`. Admin-frontend (v4): `module.exports = { plugins: { '@tailwindcss/postcss': {} } }`.

**Confidence MEDIUM** for all of these — the RESEARCH lists the package versions and the responsibility ("identical-but-duplicated") but doesn't ship literal file contents.

**Executor research budget tag:** **`read_first` budget LOW** for these — they are off-the-shelf Vite+React+TS templates. The planner should treat them as low-research, copy-from-Vite-create-template tasks; do NOT spend much agent time on them.

---

### Group E — Documentation

#### `docs/branching.md` (docs, dev-loop)

**Analog source:** RESEARCH.md §Pattern 11 (lines 1123–1162) — verbatim full markdown file.

**Critical content the executor must keep verbatim:**
- Trunk-based on `main`. (Reconcile with current repo `master` per RESEARCH §Open Question 1 / Assumption A6 / A13 — *this is the only Phase 1 file with non-trivial open question;* planner must add a "rename `master` to `main` OR update doc to `master`" task.)
- "The Makefile is intentionally worktree-agnostic" — D-09 guard.
- "What does NOT live in the Makefile" section explicitly forbids `wt-*` / `worktree.*` Make targets.

---

#### `docs/adr/0001-org-id-convention.md` (docs, post-Phase-3 reference)

**Analog source:** RESEARCH.md §Pattern 11 (lines 1166–1271) — verbatim full ADR.

**Critical content:**
- `SINGLE_TENANT_ORG_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")` (RESEARCH line 1203, 1216).
- The SQLAlchemy 2.0 typed mapped column shape with `Index("ix_<table>_org_id_id", "org_id", "id")` composite index (RESEARCH lines 1192–1211).
- The "Migration pattern for forks layering multi-tenancy" 4-step recipe (RESEARCH lines 1263–1268).
- ADR follows Michael Nygard shape (Status / Date / Context / Decision / Consequences / Alternatives) per RESEARCH §Don't Hand-Roll line 1512.

---

#### `docs/testing/llm-mocking.md` (docs, post-Phase-5/8 reference)

**Analog source:** RESEARCH.md §Pattern 11 (lines 1275–1366) — verbatim full strategy doc.

**Critical content:**
- 4 layers: unit-mock / tool-schema-integration / VCR-cassette / manual-smoke (RESEARCH lines 1293–1344).
- Cassette redaction rule for `Authorization`, `OpenAI-Organization`, `OpenAI-Project`, `Set-Cookie` (RESEARCH lines 1326–1328).
- "Phase 1's contract" section — strategy only, no fixtures or test code (RESEARCH lines 1360–1366).

---

#### `FORK_CHECKLIST.md` (docs, post-fork)

**Analog source:** RESEARCH.md §Pattern 11 (lines 1371–1483) — verbatim full skeleton.

**5 sections (D-13):**
1. Replace dummy CRM
2. Rotate secrets
3. Wipe demo data
4. Adjust security and posture (multi-tenancy, real user auth, rate limiting, CORS/CSP, HttpOnly cookies)
5. Frontend re-fork (or pin) decisions

**Phase-8-finalisation markers:** every `<!-- TODO: Phase 8 -->` placeholder must be left in place — Phase 8 (POL-05) finalises the content.

**Validation hook:** RESEARCH §Validation FOUND-07 line 1771 — `grep -E "^## (1\.|2\.|3\.|4\.|5\.)" FORK_CHECKLIST.md | wc -l` must equal 5.

---

### Group F — Foundation test fixtures (`tests/foundation/*.sh`)

**Analog source for all five:** RESEARCH.md §Code Examples (lines 1616–1694) ships the runnable bash patterns; RESEARCH §Validation Architecture (lines 1762–1789) ships the file names and acceptance criteria.

#### `tests/foundation/test_precommit_secret.sh` (D-10)

**RESEARCH §Code Examples lines 1635–1646 — verbatim recipe:**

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

Wrap in `set -euo pipefail`; assert via exit-code instead of `echo` for CI-friendliness.

#### `tests/foundation/test_precommit_run_sync_ban.sh` (D-11)

RESEARCH §Code Examples lines 1648–1664 — verbatim recipe (creates `services/backend/app/_test_ban.py` containing `Runner.run_sync(some_agent, "hello")`, asserts pre-commit rejects, cleans up).

#### `tests/foundation/test_precommit_ruff.sh`

RESEARCH §Code Examples lines 1666–1679 — `echo "import sys" > services/backend/app/_test_lint.py` (unused import), assert pre-commit rejects or auto-fixes.

#### `tests/foundation/test_precommit_prettier.sh`

RESEARCH §Code Examples lines 1681–1694 — `echo "const x = 'unformatted';" > services/user-frontend/src/_test_fmt.ts`, assert pre-commit rejects or auto-fixes.

#### `tests/foundation/test_demo_health.sh`

**Analog source:** RESEARCH §Code Examples lines 1620–1631 + RESEARCH §Validation FOUND-08a row line 1772.

**Recipe:**

```bash
# After `make demo`, assert all 6 healthy containers:
make demo
sleep 60
EXPECTED_HEALTHY=6
ACTUAL_HEALTHY=$(docker compose -f docker-compose.yml ps --filter "health=healthy" -q | wc -l | tr -d ' ')
[[ "$ACTUAL_HEALTHY" -ge "$EXPECTED_HEALTHY" ]] || exit 1
```

Note (RESEARCH §Validation line 1772): not all containers necessarily have healthchecks defined; the alternative assertion is "running + healthcheck where defined." The Phase 1 Dockerfiles ship HEALTHCHECK directives for backend/crm (Pattern 3) and FE (Pattern 4), and Compose ships healthchecks for postgres + redis (Pattern 5) — so all 6 should report healthy.

---

### Group G — Root hygiene files

#### `.gitignore` (config, commit-time)

**Analog source:** RESEARCH.md §Pattern 10 (lines 1033–1087) — verbatim full file.

**Critical inclusions:**
- `parsed_data/` line 1067 — Phase 2 will produce this; gitignored to prevent commit drift.
- `!.env.example` and `!services/*/.env.example` negation lines at the bottom (RESEARCH lines 1085–1086) — must come AFTER the `.env` rules.

---

#### `.editorconfig` (config, dev-loop)

**Analog source:** RESEARCH.md §Pattern 10 (lines 1091–1112) — verbatim.

**Critical:** the `[Makefile]` block uses `indent_style = tab` (RESEARCH line 1107). Without it, an editor that converts tabs to spaces silently breaks every Make recipe.

---

#### `infra/.gitkeep` or `infra/README.md`

**Analog source:** None literal in RESEARCH. ARCHITECTURE.md §2 lists `infra/` as a top-level dir; RESEARCH §Recommended Project Structure does not list a Phase 1 file under `infra/`.

**Composed content:** Either `infra/.gitkeep` (empty file to track empty dir in git) OR `infra/README.md` saying "Reserved for Phase 8 (TOOL-01, TOOL-02): Prometheus scrape config + Grafana provisioning."

**Confidence MEDIUM** — choose either; planner picks one and notes the choice.

---

## Shared Patterns (cross-cutting)

These patterns recur across multiple Phase 1 files and the planner should reference them with a single source of truth:

### Shared Pattern 1: Multi-stage Docker build with cache mount

**Source:** RESEARCH §Pattern 3 (Python) + RESEARCH §Pattern 4 (FE) + STACK.md §Containerisation.

**Apply to:** `services/backend/Dockerfile`, `services/crm/Dockerfile`, `services/user-frontend/Dockerfile`, `services/admin-frontend/Dockerfile`.

**Common excerpt — cache-mount layer:**

```dockerfile
# Python (uv):
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

# Node (npm):
RUN --mount=type=cache,target=/root/.npm npm ci
```

### Shared Pattern 2: Container as canonical execution environment (D-08)

**Source:** RESEARCH §Pattern 2 (Makefile delegation) + CONTEXT.md D-08 + CLAUDE.md "Conventions".

**Apply to:** every per-service `make` target in `Makefile`.

**Excerpt:**

```makefile
test-backend: ## Run pytest in the backend container
	docker compose exec -T backend uv run pytest
```

The `-T` flag is mandatory (RESEARCH §Pitfall B). Per-service `Makefile`s do NOT exist (RESEARCH §Anti-Patterns line 1488).

### Shared Pattern 3: Single root `.env` (FOUND-04, Pitfall #21)

**Source:** RESEARCH §Pattern 9 + Pattern 6 `forbid-env-files` hook + Pattern 10 `.gitignore`.

**Apply to:** `docker-compose.yml` (every `services.*` block uses `env_file: .env`), `.gitignore`, `.pre-commit-config.yaml`, `.env.example`.

**Triple defence:**
1. `.gitignore` excludes `.env`, `services/*/.env`, etc. (RESEARCH §Pattern 10 lines 1062–1066).
2. Pre-commit `forbid-env-files` local hook fails the commit (RESEARCH §Pattern 6 lines 754–761).
3. gitleaks scans the staged content for secrets (RESEARCH §Pattern 6 lines 800–807).

### Shared Pattern 4: Identical-but-duplicated per-service lint configs

**Source:** ARCHITECTURE.md §"Shared linting / formatting" + RESEARCH §Architectural Responsibility Map.

**Apply to:** `services/{backend,crm}/pyproject.toml` (Ruff + mypy + pytest stanzas), `services/{user-frontend,admin-frontend}/.eslintrc.cjs` (or `eslint.config.js`), `services/{user-frontend,admin-frontend}/.prettierrc.json`.

**Anti-pattern (RESEARCH §Anti-Patterns line 1489):** NO root-level `eslint.config.js`, NO `packages/shared/`, NO root `tools/`. Each service is self-contained for fork portability.

### Shared Pattern 5: Documented placeholder for deferred work

**Source:** RESEARCH §Pattern 2 (Makefile placeholder targets), §Pattern 7 (`app/main.py` stub docstring), §Pattern 11 (FORK_CHECKLIST `<!-- TODO: Phase N -->` markers), §Pattern 9 (`.env.example` `[Phase N]` group tags).

**Apply to:** every Phase 1 file that names a future Phase's work. Pattern: `[Phase N] Placeholder — implementation lands in Phase X` (Make), `Do NOT add X here in Phase 1` (Python docstrings), `<!-- TODO: Phase 8 -->` (Markdown), `[Phase N] <description>` (env file group headers).

This single pattern is the highest-blast-radius convention in Phase 1 — every later phase relies on the consistent placeholder shape to find its own work.

---

## Blast Radius & Fork Sensitivity

### Blast radius (does the file affect every later phase?)

**HIGH blast radius — touched by every later phase:**

- `Makefile` — every later phase adds targets or fills placeholder targets.
- `docker-compose.yml` + `docker-compose.override.yml` — Phase 2 adds CRM volumes (already declared), Phase 3 wires backend env, Phase 8 adds prometheus + grafana service blocks.
- `.env.example` — every later phase activates a forward-declared variable group.
- `.pre-commit-config.yaml` — Phase 5 will rely on the `Runner.run_sync` ban; Phase 7 may add new ESLint rules.
- `services/backend/pyproject.toml` — Phase 3 adds pydantic-settings/structlog/sqlalchemy/etc; Phase 4 adds openai-chatkit; Phase 5 adds openai-agents.
- `services/crm/pyproject.toml` — Phase 2 adds sqlalchemy/asyncpg/alembic/polyfactory.
- ARCHITECTURE-defining files (Dockerfiles, nginx.conf, compose service shape) — Phase 8 only tunes; the shape is final.

**MEDIUM blast radius:**

- `docs/adr/0001-org-id-convention.md` — Phase 3 BEND-03 enforces; later phases reference for migrations.
- `docs/testing/llm-mocking.md` — Phase 5+ tests reference for layer selection.

**LOW blast radius (Phase 1-only or read-once):**

- `tests/foundation/*.sh` — Phase 1 acceptance only; later phases run `make test` which delegates per-service.
- `services/<svc>/app/main.py` Phase 1 stub — Phase 3 replaces backend version; Phase 2 replaces CRM version.
- `services/<fe>/src/App.tsx` placeholder — Phase 7 replaces wholesale (UFE-01 forks `customer-support`; AFE-01 forks TailAdmin).

### Fork sensitivity (must a commercial fork edit this file?)

**YES — fork operator must edit (per FORK_CHECKLIST):**

- `.env.example` — rotate every dev sentinel (`JWT_SECRET`, `OPENAI_API_KEY`, `CHATKIT_DOMAIN_KEY`, `ADMIN_PASSWORD`, `POSTGRES_PASSWORD`, `GRAFANA_ADMIN_PASSWORD`).
- `Makefile` — delete CRM targets if dummy CRM is removed (FORK_CHECKLIST §1).
- `docker-compose.yml` + `docker-compose.override.yml` — delete `crm:` block if dummy CRM is removed.
- `FORK_CHECKLIST.md` — fork operator walks through it and ticks items.
- `services/{user-frontend,admin-frontend}/src/App.tsx` (Phase 7-shipped versions; Phase 1 placeholders are forked unconditionally) — replace logo / theme / brand tokens.
- `docs/branching.md` — fork's branching policy may differ.

**NO — fork operator typically does not edit:**

- `services/<svc>/Dockerfile` — production-shape stays; Phase 8 may tune cache mounts but forks don't.
- `services/<svc>/pyproject.toml` deps — forks add their own deps but the Phase 1 minimum stays.
- `.pre-commit-config.yaml` — forks may add custom hooks but the Phase 1 hooks survive.
- `.gitignore`, `.editorconfig`, `nginx.conf`, `docs/adr/0001-org-id-convention.md` — invariant across forks.
- `docs/testing/llm-mocking.md` — strategy doc; forks may reuse or replace.

---

## No Analog Found (executor must compose from primitives)

The following files have NO copy-pasteable analog in RESEARCH.md and only partial guidance from STACK.md / ARCHITECTURE.md. **Planner should give these tasks a HIGH-priority `read_first` budget** so the executor reads upstream references (Vite create-template defaults, Tailwind v4 docs, ESLint v9 flat-config docs) before composing.

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| `services/<fe>/vite.config.ts` | config | build-time | RESEARCH lists `vite@^7.1.9` and `@vitejs/plugin-react-swc` but no literal config file. Executor adapts Vite create-template default for React+TS. **read_first: HIGH** |
| `services/<fe>/tsconfig.json` | config | build-time | Standard React 19 + Vite + bundler-resolution TS config. RESEARCH names TS 5.6 (user) / 5.7 (admin) but no literal file. **read_first: HIGH** |
| `services/<fe>/.eslintrc.cjs` (or `eslint.config.js`) | config | commit-time | ESLint 9 ships flat config by default; choosing flat vs legacy is a non-trivial decision the planner should lock. RESEARCH lists peer deps but not config shape. **read_first: HIGH** |
| `services/<fe>/.prettierrc.json` | config | commit-time | RESEARCH names `prettier@3.3.3` but no literal config. Minimal opinionated defaults are fine. **read_first: MEDIUM** |
| `services/<fe>/postcss.config.js` | config | build-time | v3 vs v4 PostCSS plugin pipeline differs; RESEARCH names the plugins (`tailwindcss` + `autoprefixer` for v3; `@tailwindcss/postcss` for v4) but no literal config files. **read_first: MEDIUM** |
| `services/<fe>/index.html` | runtime | boot-time | Vite-default boilerplate. **read_first: LOW** |
| `services/<svc>/.dockerignore` | config | build-time | Content list in RESEARCH §Open Question 4; literal file not in RESEARCH. **read_first: LOW** |
| `services/<fe>/.dockerignore` | config | build-time | Analogous to backend `.dockerignore` plus FE-specific exclusions (`node_modules/`, `dist/`, `.vite/`). **read_first: LOW** |
| `services/<fe>/README.md` | docs | first-clone | 5-line stub per RESEARCH §Open Question 2. **read_first: LOW** |
| `services/<svc>/README.md` | docs | first-clone | Same. **read_first: LOW** |
| `infra/.gitkeep` (or `infra/README.md`) | infra | post-Phase-8 | Phase 1 only ensures the directory exists; Phase 8 fills it. **read_first: LOW** |
| `README.md` (root) | docs | first-clone | RESEARCH references it implicitly (Pitfalls A, D, E say "Document in README.md") but no literal file. Standard "clone → `make demo`" quick-start. **read_first: MEDIUM** |
| `services/<svc>/pyproject.toml` `[tool.*]` stanzas | config | build-time / test-loop | RESEARCH ships `[project]` block; `[tool.ruff]`, `[tool.mypy]`, `[tool.pytest.ini_options]` must be composed from STACK.md tool versions and Pitfall F (Ruff lockstep) / pytest-asyncio mode `auto` guidance. **read_first: HIGH** |
| `services/<svc>/tests/__init__.py`, `services/<svc>/app/__init__.py` | runtime | build-time | Empty package markers. **read_first: NONE** |

---

## Pre-Existing Reference Files (UNTOUCHED by Phase 1)

These files exist at repo root and Phase 1 must NOT modify them. They are listed here so the planner does not accidentally include them in any change set:

| File | Owner | Role |
|------|-------|------|
| `CLAUDE.md` | project conventions | authoritative source for the "Conventions" block; Phase 1 reads, never writes |
| `PROJECT_KICKOFF.md` | original kickoff brief | reference; source of "Don't wrap ChatKit/Agents primitives" rule |
| `api_products_maslotom.py` | reference parser | Phase 2 reads its row shape; Phase 1 leaves it untouched |
| `.planning/**` | GSD-managed | Phase 1 reads CONTEXT/RESEARCH; never writes |
| `.claude/**` | Claude tooling | not modified |
| `.git/**` | VCS state | not modified |

---

## Metadata

**Analog search scope:**
- Working directory `/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo` and all subdirectories
- `find … -maxdepth 3 -type f` showed only the 3 pre-existing files (`CLAUDE.md`, `PROJECT_KICKOFF.md`, `api_products_maslotom.py`)
- No source files exist outside `.planning/` and `.claude/`

**Files scanned (in-repo for analogs):** 3 (none usable as source-code analogs — `api_products_maslotom.py` is reference data; `CLAUDE.md` and `PROJECT_KICKOFF.md` are project docs).

**Files read during pattern extraction (.planning artifacts):**
- `.planning/phases/01-foundation-build-harness/01-CONTEXT.md` — full file (read once, 159 lines)
- `.planning/phases/01-foundation-build-harness/01-RESEARCH.md` — targeted reads of §"Recommended Project Structure", §"Pattern 1" through §"Pattern 11", §"Architectural Responsibility Map", §"Standard Stack", §"Validation Architecture", §"Code Examples", §"Anti-Patterns", §"Don't Hand-Roll", §"Common Pitfalls", §"Assumptions Log" (six non-overlapping reads)
- `.planning/research/STACK.md` — full file (read once, 612 lines) — used for upstream Dockerfile and Compose pattern verification
- `.planning/PROJECT.md` — full file (119 lines)
- `CLAUDE.md` — full file (91 lines)

**External / upstream references the planner should pre-read for the "No analog" files:**
- Vite `create-vite` template defaults (`vite.config.ts`, `tsconfig.json`, `index.html`, `src/main.tsx` shape)
- ESLint 9 flat-config docs (https://eslint.org/docs/latest/use/configure/configuration-files)
- Tailwind v4 PostCSS plugin docs (https://tailwindcss.com/docs/installation/using-postcss)
- `astral-sh/uv` Dockerfile examples (https://github.com/astral-sh/uv) — already adapted into RESEARCH §Pattern 3
- gitleaks pre-commit README (already adapted into RESEARCH §Pattern 6)

**Pattern extraction date:** 2026-05-02

**Confidence summary:**
- Files with HIGH-confidence exact analog: 30 / 56 (~54%) — all of Group A, Group B, Group E, Group F, plus Pattern 3/4/7/8 outputs in Groups C and D.
- Files with MEDIUM-confidence role-match: 25 / 56 (~45%) — primarily FE config files (vite/tsconfig/eslint/prettier/postcss) and per-service `pyproject.toml` `[tool.*]` stanzas.
- Files with LOW-confidence (no analog): 1 / 56 (~1%) — `infra/.gitkeep` is a coin-flip between `.gitkeep` vs 1-line README; either is fine.

**Outstanding open question for the planner:**
- RESEARCH §Open Question 1 / Assumption A6 / A13 — the repo's default branch is `master` but `docs/branching.md` says `main`. Planner must add a Phase 1 task to either rename the branch OR update `docs/branching.md` to use `master`. **This is the only Phase 1 file with non-trivial unresolved ambiguity.**
