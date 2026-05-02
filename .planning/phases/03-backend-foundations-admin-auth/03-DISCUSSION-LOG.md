# Phase 3: Backend Foundations + Admin Auth - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-05-03
**Phase:** 03-backend-foundations-admin-auth
**Areas discussed:** Admin seed lifecycle, Production secret enforcement
**Areas deferred to Claude's discretion:** Models scope, JWT lifecycle

---

## Gray Area Selection

| Option | Description | Selected |
|--------|-------------|----------|
| Models scope | Full 7-model schema in Phase 3 vs AdminUser/AgentConfig only with Phase 4/5 adding the rest | |
| JWT lifecycle | Refresh strategy, logout strategy, TTL, `me` endpoint shape | |
| Prod-secret enforcement | Which secrets gated, where check lives, hard fail vs warn | ✓ |
| Admin seed lifecycle | Lifespan vs Make target vs both, idempotency strategy | ✓ |

**User's choice:** Admin seed lifecycle, Prod-secret enforcement.

---

## Admin seed lifecycle

### Q1 — When does the admin seed run?

| Option | Description | Selected |
|--------|-------------|----------|
| Lifespan startup only | Backend container auto-seeds on every startup; no Make target body. Demo runs `make demo` and it just works. Failed seed crashes startup. | |
| Make target only | Seed runs only via `make seed-admin`. Backend startup does nothing. Matches `seed-crm` pattern. Every fresh demo requires `make seed-admin`. | ✓ |
| Both — lifespan + Make target | Auto-seeds AND `make seed-admin` callable on demand. Two code paths into the same shared module. | |

**User's choice:** Make target only.

**Notes:** Selected the cleanest separation of concerns and the strongest mirror of Phase 2's CRM seed pattern (D-04 there). Demo walkthrough flow becomes `make demo` → `make migrate` → `make seed` (which already chains `seed-crm` + `seed-admin` via the existing Phase 1 placeholder), so the user doesn't have to type the new target by name.

### Q2 — What does `make seed-admin` do on re-run when the admin already exists?

| Option | Description | Selected |
|--------|-------------|----------|
| Skip-if-exists (no-op) | First call inserts; subsequent calls find the email and exit 0. Rotating ADMIN_PASSWORD requires direct DB access. | |
| Upsert (re-hash from .env) | Every call re-hashes ADMIN_PASSWORD and overwrites password_hash for ADMIN_EMAIL. `vim .env && make seed-admin` rotates. | ✓ |
| Insert-only with --force flag | Default = skip-if-exists; `make seed-admin FORCE=1` triggers upsert. Two code paths in the seed module. | |

**User's choice:** Upsert (re-hash from .env).

**Notes:** Directly serves FORK_CHECKLIST §2 secret rotation — rotation stays mechanical. Trade-off accepted: a developer who manually changes the admin password in DB will be silently reverted on next `make seed-admin`; the .env is the documented source of truth.

---

## Production secret enforcement

### Q1 — Which env vars get the "refuse to boot in production" guard?

| Option | Description | Selected |
|--------|-------------|----------|
| JWT_SECRET | Phase 3 owns. Refuse boot if `dev-secret-change-me` in production. Highest stakes. | ✓ |
| ADMIN_PASSWORD | Phase 3 owns. Refuse boot if `admin-change-me` in production. FORK_CHECKLIST §2. | ✓ |
| CHATKIT_DOMAIN_KEY (forward-looking) | Phase 4 owns. Decide: include in Phase 3 (one-shot) vs add in Phase 4 (cleaner boundary)? | |
| OPENAI_API_KEY default | Forward-looking; Phase 3 doesn't call OpenAI but a missing key would break Phase 4/5 silently. | ✓ |

**User's tentative choice:** JWT_SECRET, ADMIN_PASSWORD, OPENAI_API_KEY.
**User clarification:** Asked Claude to clarify forward-looking checks, phase boundary, failure shape, and what counts as "default." After clarification, user said "proceed with your best guesses on everything above."

**Best-guess refinement:**
- **Three secrets gated:** JWT_SECRET, ADMIN_PASSWORD, OPENAI_API_KEY (per user's tentative selection).
- **CHATKIT_DOMAIN_KEY skipped:** Phase 4 will add it to the same validator when it owns ChatKit configuration (cleaner phase boundary; one-line addition).
- **GRAFANA_ADMIN_PASSWORD skipped:** Grafana provisioning's concern (Phase 8), not the backend's startup validator.

### Q2 — Where does the check live? (best-guess)

Settings `@model_validator(mode='after')` at module load time (eager `settings = Settings()` matches CRM `services/crm/app/config.py`). Process exits non-zero before lifespan starts when the gate trips.

### Q3 — Failure shape? (best-guess)

Raise `ValueError` from the validator → process exits non-zero. `ENVIRONMENT=development` (default in `.env.example`) and `=demo` skip all checks; only `=production` enforces. Rationale: `demo` is the local-laptop / hosted-demo profile that intentionally ships with dev defaults; `production` is the per-client commercial-fork posture.

### Q4 — What counts as "default"? (best-guess)

Exact-string match against the placeholder values in `.env.example`. A hardcoded `_DEV_DEFAULTS` dict in `app/settings.py` is the canonical source. Substring matching rejected as too brittle. Lockstep with `.env.example` documented in module docstring.

---

## Claude's Discretion

The user did not select these gray areas. Claude picks concrete details aligned with locked decisions and Phase 2 CRM precedent. See CONTEXT.md `<decisions>` D-08..D-19 for full detail. Summary:

- **D-08 Models scope** — full 7-model schema in Phase 3 (per ROADMAP SC2). All 7 BEND-03 tables created by one Alembic migration. Phase 4/5 write rows into pre-existing tables.
- **D-09 JWT lifecycle** — HS256, 12h TTL (matches calcified `JWT_TTL_SECONDS=43200`), stateless re-login on expiry, stateless logout (client discards), no Redis denylist in v1.
- **D-10 Phase 3 admin REST surface** — `POST /api/admin/auth/login`, `POST /api/admin/auth/logout` (204), `GET /api/admin/auth/me`. Auth dep at router level so Phase 6 endpoints inherit.
- **D-11 Logging shape** — structlog JSON; pre-stage 3 contextvar slots (request_id always; conversation_id + turn_id pre-staged for Phase 4/5 to populate without retrofit).
- **D-12 Metrics surface** — HTTP-auto via `prometheus-fastapi-instrumentator` + custom collectors registered with zero values (Pitfall #18 cold-start mitigation).
- **D-13 App factory shape** — module-level `app = FastAPI(lifespan=lifespan)` matching CRM precedent. No `def create_app()` factory in v1.
- **D-14 DB session pattern** — mirrored from CRM verbatim (request-scoped, commit-on-success, rollback-on-exception, `SessionDep` type alias). Pool 10/5 + pre-ping.
- **D-15 Backend Alembic** — mirrors CRM `services/crm/alembic/env.py` with all 4 Pitfall #9 mitigations.
- **D-16 Test posture** — pytest + httpx AsyncClient + `BACKEND_TEST_DATABASE_URL` (mirrors CRM `D-15`). Phase 3 fills `services/backend/tests/conftest.py` placeholder.
- **D-17 pyproject.toml additions** — sqlalchemy/asyncpg/alembic/pydantic-settings/argon2-cffi/pyjwt/structlog/prometheus-client/prometheus-fastapi-instrumentator. Pitfall F lockstep maintained.
- **D-18 `.env.example` updates** — activate `BACKEND_DATABASE_URL`, add `BACKEND_TEST_DATABASE_URL`, activate `REDIS_URL`. `infra/postgres/init.sql` adds `agentkit` + `agentkit_test` databases.
- **D-19 HEALTHCHECK switch** — Dockerfile flips from `/health` to `/ready` once Phase 3 wires real Postgres probe in `/ready`.

---

## Deferred Ideas

See CONTEXT.md `<deferred>` for full list. Highlights from this discussion:
- **`CHATKIT_DOMAIN_KEY` prod-secret gate** → Phase 4 (cleaner phase boundary).
- **`GRAFANA_ADMIN_PASSWORD` prod-secret gate** → Phase 8 (Grafana provisioning's concern, not backend's).
- **Sliding refresh / refresh-token pair / Redis logout denylist** → not in v1; admin re-logs on TTL expiry; FORK_CHECKLIST §2 calls out denylist as a fork concern.
- **Audit log / multi-admin / orphan admin GC on email change** → v2 (FUT-03).
