# services/crm

Phase 1 stub — minimal FastAPI app with `GET /health`. Real implementation lands in
Phase 2 (CRM-01..CRM-08): catalog/orders/returns/FAQs endpoints, Postgres schema isolated
from the backend (Pitfall #14), Alembic migrations, deterministic seed.

This service is **designed to be deleted** when forking — see `FORK_CHECKLIST.md` §1.

- See repo root `README.md` for `make demo` / `make dev` quick-start.
- See `.planning/ROADMAP.md` §Phase 2 for the planned implementation.
- Per-service Make targets: `make dev-crm`, `make test-crm`, `make lint-crm`, `make fmt-crm`, `make migrate-crm`, `make seed-crm`.
