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
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-22s\033[0m %s\n", $$1, $$2}'

##@ Lifecycle

.PHONY: demo dev up down build logs ps clean fresh \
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

##@ Quality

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

test-user-frontend: ## Run vitest in the user-frontend container (Phase 7)
	@echo "[Phase 1] Placeholder — implementation lands in Phase 7 (UFE-* tests)"

test-admin-frontend: ## Run vitest in the admin-frontend container (Phase 7)
	@echo "[Phase 1] Placeholder — implementation lands in Phase 7 (AFE-* tests)"

test-unit: ## Run unit tests across services
	@$(MAKE) test-backend test-crm

test-integration: ## Run integration tests (Phase 8)
	@echo "[Phase 1] Placeholder — implementation lands in Phase 8 (TEST-02)"

e2e: ## Run Playwright E2E suite (Phase 8)
	@echo "[Phase 1] Placeholder — implementation lands in Phase 8 (TEST-04)"

##@ Data

.PHONY: migrate seed migrate-backend migrate-crm seed-crm seed-admin

migrate: migrate-backend migrate-crm ## Run all migrations (Phase 2/3)

migrate-backend: ## Run Alembic migrations in the backend container (Phase 3)
	@echo "[Phase 1] Placeholder — implementation lands in Phase 3 (BEND-02)"

migrate-crm: ## Run Alembic migrations in the crm container (Phase 2)
	@echo "[Phase 1] Placeholder — implementation lands in Phase 2 (CRM-01)"

seed: seed-crm seed-admin ## Seed all services with demo data

seed-crm: ## Seed CRM with realistic catalog/orders/returns (Phase 2)
	@echo "[Phase 1] Placeholder — implementation lands in Phase 2 (CRM-07)"

seed-admin: ## Seed the bootstrap admin user (Phase 3)
	@echo "[Phase 1] Placeholder — implementation lands in Phase 3 (AUTH-01)"
