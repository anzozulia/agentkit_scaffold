# AgentKit Scaffold — root Makefile
# This is the only Makefile in the repo; per-service tasks delegate via `docker compose exec`.
# Every target carries a `## ` docstring on the same line; `make help` greps them out.
#
# Conventions:
#   - <action>-<service> hyphenated naming (e.g., test-backend, lint-admin-frontend) — D-07
#   - All recipes assume `bash` (SHELL :=) — Pitfall G
#   - `docker compose exec -T <svc> <cmd>` for per-service delegation — Pitfall B
#   - `make demo` uses `-f docker-compose.yml` (skip override); `make dev` auto-merges override — D-05
#   - Branch-policy-agnostic; no GSD-tooling wrappers — D-09
#   - Future-phase targets print "[Phase 1] Placeholder — implementation lands in Phase X" and exit 0 — D-06

SHELL := /bin/bash
.DEFAULT_GOAL := help

##@ General

.PHONY: help
help: ## Show this help message
	@grep -E '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-22s\033[0m %s\n", $$1, $$2}'

##@ Lifecycle

.PHONY: demo dev up down build logs ps clean fresh backend-up \
        dev-backend dev-crm dev-user-frontend dev-admin-frontend

demo: ## Build + start the stack in demo mode (production-shape; no mounts)
	docker compose -f docker-compose.yml up -d --build

dev: ## Start the stack with hot-reload (auto-merges docker-compose.override.yml)
	docker compose up -d --build

dev-backend: ## Bring up only backend with dev override (hot-reload)
	docker compose up -d --build backend

dev-crm: ## Bring up only crm with dev override (hot-reload)
	docker compose up -d --build crm

dev-user-frontend: ## Bring up only user-frontend (Vite hot-reload)
	docker compose up -d --build user-frontend

dev-admin-frontend: ## Bring up only admin-frontend (Vite hot-reload)
	docker compose up -d --build admin-frontend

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

backend-up: ## Bring up only the backend service (build if needed) — Phase 3 SC1 entry point
	docker compose up -d --build backend

##@ Quality

.PHONY: lint fmt test test-unit test-integration e2e \
        lint-backend lint-crm lint-user-frontend lint-admin-frontend \
        fmt-backend  fmt-crm  fmt-user-frontend  fmt-admin-frontend \
        test-backend test-crm test-user-frontend test-admin-frontend test-frontends \
        test-tool-schemas sync-deps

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

test: test-backend test-crm test-user-frontend test-admin-frontend test-integration ## Run all OFFLINE tests (backend + crm + frontends + integration; offline = no external network)
	@echo ""
	@echo "[make test] All offline suites green."
	@echo "[make test] For E2E + cold-start smoke, run:"
	@echo "[make test]   make e2e                                                                # Playwright (requires compose up + MOCK_LLM=1)"
	@echo "[make test]   bash services/backend/tests/foundation/test_demo_cold_start.sh          # Phase 8 SC#1 smoke (DESTRUCTIVE: runs make clean first)"

test-backend: ## Run pytest in the backend container
	docker compose exec -T backend uv run pytest

test-tool-schemas: ## AI-04 / Pitfall #5 — verify every function_tool schema is OpenAI-strict-compatible (Phase 5 SC5)
	@docker compose ps -q backend 2>/dev/null | grep -q . || \
	 (echo "ERROR: backend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T backend uv run pytest tests/test_tool_schemas.py -x

test-crm: ## Run pytest in the crm container
	docker compose exec -T crm uv run pytest

test-user-frontend: ## Run vitest in the user-frontend container
	@docker compose ps -q user-frontend 2>/dev/null | grep -q . || \
	 (echo "ERROR: user-frontend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T user-frontend npm run test

test-admin-frontend: ## Run vitest in the admin-frontend container
	@docker compose ps -q admin-frontend 2>/dev/null | grep -q . || \
	 (echo "ERROR: admin-frontend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T admin-frontend npm run test

test-frontends: test-user-frontend test-admin-frontend ## Run vitest suites for both frontends

test-unit: ## Run unit tests across services
	@$(MAKE) test-backend test-crm

test-integration: ## TEST-02 — Backend integration tests against real Postgres + CRM (compose-spun-up)
	@docker compose ps -q backend 2>/dev/null | grep -q . || \
	 (echo "ERROR: backend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	@docker compose ps -q crm 2>/dev/null | grep -q . || \
	 (echo "ERROR: crm container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T backend uv run pytest tests/integration -x

e2e: ## TEST-04 — Playwright E2E suite (Chromium; requires MOCK_LLM=1 backend; demo-shape)
	# Pre-check: .env must declare MOCK_LLM=1 so the backend container reads it
	# at startup (env-file is read at compose-up, not by shell prefix on pytest).
	# The dev override would replace the nginx frontends with Vite dev-server —
	# the E2E tests target the production-shape nginx build, so use -f
	# docker-compose.yml explicitly (skip override). --wait blocks on
	# healthchecks (Compose v2.18+ / Pitfall #7).
	@grep -E '^MOCK_LLM=1$$' .env >/dev/null 2>&1 || \
	  (echo "ERROR: .env must declare MOCK_LLM=1 before make e2e (see docs/testing/llm-mocking.md §7)" && exit 1)
	docker compose -f docker-compose.yml up -d --wait
	@cd e2e && uv sync >/dev/null
	@cd e2e && uv run playwright install --with-deps chromium 2>&1 | tail -3
	cd e2e && uv run pytest -x

sync-deps: ## D-04 papercut #2 — restart backend then re-sync dev extras (macOS overlay-fs workaround per Pitfall #4)
	docker compose restart backend
	@sleep 2
	docker compose exec -T backend uv sync --frozen --extra dev
	@echo "Dev deps re-synced. Continue with your edits."

##@ Observability

.PHONY: grafana grafana-reset-password

grafana: ## TOOL-05 — Open Grafana dashboard in default browser
	@docker compose ps -q grafana 2>/dev/null | grep -q . || \
	 (echo "ERROR: grafana container is not running. Run 'make demo' first." && exit 1)
	@echo "Opening Grafana at http://localhost:3000"
	@echo "  username: admin     (literal — NOT your admin@example.com email)"
	@echo "  password: $${GRAFANA_ADMIN_PASSWORD:-admin-change-me}"
	@if command -v open >/dev/null 2>&1; then \
		open http://localhost:3000/dashboards; \
	elif command -v xdg-open >/dev/null 2>&1; then \
		xdg-open http://localhost:3000/dashboards; \
	else \
		echo "No 'open' or 'xdg-open' found; visit http://localhost:3000/dashboards manually"; \
	fi

# Grafana persists the admin password into its own SQLite DB on FIRST start.
# After first start, the GF_SECURITY_ADMIN_PASSWORD env var is IGNORED — the
# stored password takes precedence. Anyone who rotates GRAFANA_ADMIN_PASSWORD
# in .env after the volume was initialised will get a 401 with the new value.
# This target re-syncs the DB password to whatever .env currently declares.
grafana-reset-password: ## Sync Grafana admin password from .env to Grafana DB (run after rotating GRAFANA_ADMIN_PASSWORD)
	@docker compose ps -q grafana 2>/dev/null | grep -q . || \
	 (echo "ERROR: grafana container is not running. Run 'make demo' first." && exit 1)
	@pw=$$(grep -E '^GRAFANA_ADMIN_PASSWORD=' .env | sed 's/^GRAFANA_ADMIN_PASSWORD=//' | sed 's/[[:space:]]*#.*//' | tr -d ' '); \
	 if [ -z "$$pw" ]; then \
	   echo "ERROR: GRAFANA_ADMIN_PASSWORD not set in .env"; exit 1; \
	 fi; \
	 docker compose exec -T grafana grafana-cli admin reset-admin-password "$$pw" && \
	 echo "✓ Grafana admin password synced from .env"

##@ Data

.PHONY: migrate seed migrate-backend migrate-backend-revision migrate-crm migrate-crm-revision seed-crm seed-admin seed-agents seed-conversations wipe-agents refresh-catalog verify-seam

migrate: migrate-backend migrate-crm ## Run all migrations (Phase 2/3)

migrate-backend: ## Run Alembic migrations in the backend container (Phase 3)
	@docker compose ps -q backend 2>/dev/null | grep -q . || \
	 (echo "ERROR: backend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T backend uv run alembic upgrade head

migrate-backend-revision: ## Generate a new Alembic revision in the backend container; usage: make migrate-backend-revision MSG="..."
	@test -n "$(MSG)" || (echo "Usage: make migrate-backend-revision MSG=\"description\"" && exit 1)
	@docker compose ps -q backend 2>/dev/null | grep -q . || \
	 (echo "ERROR: backend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T backend uv run alembic revision --autogenerate -m "$(MSG)"

migrate-crm: ## Run Alembic migrations in the crm container (Phase 2)
	docker compose exec -T crm uv run alembic upgrade head

migrate-crm-revision: ## Generate a new Alembic revision in the crm container; usage: make migrate-crm-revision MSG="..."
	@test -n "$(MSG)" || (echo "Usage: make migrate-crm-revision MSG=\"description\"" && exit 1)
	docker compose exec -T crm uv run alembic revision --autogenerate -m "$(MSG)"

seed: seed-crm seed-admin seed-agents seed-conversations ## Seed all services with demo data

seed-crm: migrate-crm ## Wipe-and-reseed the CRM database from seed/products.json + faker
	@docker compose ps -q crm 2>/dev/null | grep -q . || \
	 (echo "ERROR: crm container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T crm uv run python -m app.seed.run

refresh-catalog: ## Re-parse maslotom.com (live) and rewrite seed/products.json + seed/images/
	docker compose exec -T crm uv run python scripts/parse_maslotom.py
	@echo "Catalog refreshed. Run 'make seed-crm' to reload the database."

verify-seam: ## Verify deleting services/crm/ leaves the rest buildable (Pitfall #14 SC5 smoke test) — POSIX-only (sed); no host PyYAML required
	@echo "Simulating fork: removing services/crm/ + crm Compose blocks ..."
	@rm -rf /tmp/agentkit_seam_test
	@cp -R . /tmp/agentkit_seam_test
	@cd /tmp/agentkit_seam_test && \
	  rm -rf services/crm && \
	  sed -i.bak -E '/^[[:space:]]{2}crm:[[:space:]]*$$/,/^[[:space:]]{0,2}[a-zA-Z]/{ /^[[:space:]]{0,2}[a-zA-Z]/!d; /^[[:space:]]{2}crm:[[:space:]]*$$/d; }' docker-compose.yml && \
	  sed -i.bak -E '/^[[:space:]]{2}crm:[[:space:]]*$$/,/^[[:space:]]{0,2}[a-zA-Z]/{ /^[[:space:]]{0,2}[a-zA-Z]/!d; /^[[:space:]]{2}crm:[[:space:]]*$$/d; }' docker-compose.override.yml && \
	  rm -f docker-compose.yml.bak docker-compose.override.yml.bak && \
	  ( ! grep -qE '^[[:space:]]+crm:[[:space:]]*$$' docker-compose.yml ) || (echo "FAIL: crm: still present in docker-compose.yml after sed strip (BL-03 false-green)" && exit 1) && \
	  ( ! grep -qE '^[[:space:]]+crm:[[:space:]]*$$' docker-compose.override.yml ) || (echo "FAIL: crm: still present in docker-compose.override.yml after sed strip (BL-03 false-green)" && exit 1) && \
	  docker compose -f docker-compose.yml config --quiet
	@echo "PASS: docker-compose.yml is valid without services/crm/"
	@rm -rf /tmp/agentkit_seam_test

# Why sed and not PyYAML: this Make target must run on any clean dev box with only
# POSIX tooling. PyYAML is NOT a host dep (host python3 is the system interpreter
# without project deps). The sed pattern above deletes the indented `crm:` service
# block by matching the `crm:` header and continuing until the next two-space-
# indented service header (or EOF). It uses macOS-compatible `-i.bak` (with backup
# suffix) and cleans up the .bak file. The resulting target requires only sed +
# cp + rm — see services/crm/scripts/README.md §"Make targets" for the full host
# requirements list.

seed-admin: migrate-backend ## Seed the bootstrap admin user (D-01: Make-target-only entry point; D-02: idempotent upsert by ADMIN_EMAIL)
	@docker compose ps -q backend 2>/dev/null | grep -q . || \
	 (echo "ERROR: backend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T backend uv run python -m app.seed.run admin

seed-agents: migrate-backend ## D-22 — Seed the 4 default agent_configs rows (idempotent upsert by `key`; AI-05 + AI-08 + AI-10)
	@docker compose ps -q backend 2>/dev/null | grep -q . || \
	 (echo "ERROR: backend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T backend uv run python -m app.seed.run agents

wipe-agents: migrate-backend ## quick-260517-i8g — DELETE stale 'order'/'catalog'/'returns' rows from agent_configs (operator cutover to mono demo); then run `make seed-agents`.
	@docker compose ps -q backend 2>/dev/null | grep -q . || \
	 (echo "ERROR: backend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T backend uv run python -m app.seed.run wipe-agents

seed-conversations: migrate-backend ## POL-01/POL-02 — seed 55 demo conversations via MOCK_LLM=1 (idempotent)
	@docker compose ps -q backend 2>/dev/null | grep -q . || \
	 (echo "ERROR: backend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T -e MOCK_LLM=1 backend uv run python -m app.seed.run conversations
