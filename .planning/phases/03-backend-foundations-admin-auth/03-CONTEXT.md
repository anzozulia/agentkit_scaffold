# Phase 3: Backend Foundations + Admin Auth - Context

**Gathered:** 2026-05-03
**Status:** Ready for planning

<domain>
## Phase Boundary

The backend FastAPI app spine that every later phase mounts onto:

- **App shape:** `services/backend/app/main.py` becomes a real FastAPI app — module-level `app = FastAPI(lifespan=lifespan)` (matches CRM precedent for fork-cleanliness consistency); lifespan builds the async engine + `async_sessionmaker`, registers Prometheus collectors, and disposes the engine cleanly on shutdown. **No factory function in v1** — `TestClient(app)` works directly. The `/health` (liveness) + `/ready` (readiness, probes Postgres) split from the Phase 1 stub stays.
- **Persistence:** SQLAlchemy 2.0 async + asyncpg + Alembic against the `agentkit` Postgres database (separate from `agentkit_crm`; both created by `infra/postgres/init.sql` from Phase 2). Every persisted model carries an `org_id` column per ADR 0001 — first time the ADR is enforced. Pitfall #9 mitigations applied (explicit model imports in `alembic/env.py`, NullPool, %-escape, run out-of-process from `make migrate-backend`); recipe is mirrored from `services/crm/alembic/env.py`. Async session pattern (`get_session` + `SessionDep`) mirrored from `services/crm/app/db.py`.
- **Models (full schema in Phase 3):** `AdminUser`, `AgentConfig`, `Conversation`, `Turn`, `ToolCall`, `chatkit_threads`, `chatkit_items` — all 7 tables created by one Alembic migration in Phase 3 per BEND-03 + ROADMAP SC2. Phase 4 (`PgChatKitStore`) and Phase 5 (`PersistRunHooks`) write rows into pre-existing tables; they do not add their own migrations for these core tables. (Phase 5 may add `agent_configs` seed-data; Phase 4 may add `chatkit_attachments` if needed for upload metadata — those are separate decisions.)
- **Settings & secret enforcement:** `services/backend/app/settings.py` with eager module-level `settings = Settings()` (CRM precedent). Pydantic-settings `@model_validator(mode='after')` raises `ValueError` if `ENVIRONMENT == 'production'` and any of `JWT_SECRET`, `ADMIN_PASSWORD`, `OPENAI_API_KEY` still equals its `.env.example` placeholder. `ENVIRONMENT=development` (default) and `=demo` skip the check. Phase 4 will add `CHATKIT_DOMAIN_KEY` to the gated set when it owns ChatKit configuration.
- **Observability:** structlog (JSON to stdout) with a request-scoped correlation ID via ASGI middleware + contextvars; pre-stage `conversation_id` and `turn_id` slots so Phase 4/5 just populate, not retrofit. Prometheus collectors registered at startup with stable surface from day one (Pitfall #18 cold-start mitigation): HTTP via `prometheus-fastapi-instrumentator` for stock metrics; custom `prometheus_client` collectors for DB pool gauge + AI-turn duration / tool-call duration / conversations-total — the AI/tool/conversation collectors have zero values in Phase 3 (real values land in Phase 5 RunHooks). `/metrics` endpoint is exposed by the same FastAPI app.
- **Auth:** JWT (PyJWT, HS256) with 12h TTL (matches calcified `JWT_TTL_SECONDS=43200`). Argon2 (argon2-cffi) for password hashing. Phase 3 ships `POST /api/admin/auth/login`, `POST /api/admin/auth/logout` (stateless: client discards token; HTTP 204), `GET /api/admin/auth/me`. Auth dependency (`Depends(get_current_admin)`) lives at the `/api/admin` router level so every Phase 6 endpoint inherits the 401 guard automatically. **No Redis denylist in v1** — single-worker uvicorn (BEND-07) means no distributed revocation problem; FORK_CHECKLIST §2 notes Redis denylist as a fork concern.
- **Admin seed:** `make seed-admin` is the only entry point (matches `seed-crm` Phase 2 pattern). Backend startup does not auto-seed. Idempotency = upsert: every call re-hashes `ADMIN_PASSWORD` from `.env` and writes by `ADMIN_EMAIL` key. Rotation story stays mechanical (`vim .env && make seed-admin`) — directly serves FORK_CHECKLIST §2.
- **Single worker:** `uvicorn --workers 1` pinned with a documented comment (BEND-07, Pitfall #3) — anticipates the in-process `ConversationBus` in Phase 5/6.

**Out of scope for Phase 3** (covered elsewhere):
- ChatKit endpoints (`POST /api/chatkit`, `/session`, `/refresh`, attachments) — Phase 4
- `PgChatKitStore` write logic — Phase 4 (Phase 3 ships only the empty `chatkit_threads` + `chatkit_items` tables)
- Agents SDK orchestration, `AgentConfig` seed data with real model+instructions, `PersistRunHooks` — Phase 5
- AI turn / tool call / conversation rows themselves — Phase 5 (Phase 3 ships only the table schemas)
- CRM HTTP client (`services/backend/app/crm/client.py`) — Phase 5
- Admin REST endpoints beyond `/auth/*` (`/conversations`, `/agents`, `/stats`) — Phase 6
- Admin WebSocket (`/ws/conversations/{id}`) — Phase 6
- Redis denylist for true logout — fork-time concern (FORK_CHECKLIST §2)
- Refresh token pair / sliding refresh — explicit deferral; admin re-logs on TTL expiry
- Admin frontend Login + JWT storage (AUTH-05, AUTH-06) — Phase 7
- `CHATKIT_DOMAIN_KEY` and `OPENAI_API_KEY` runtime use — Phase 4
- Audit log for admin actions, multi-admin support — v2 (FUT-03)

</domain>

<decisions>
## Implementation Decisions

### Admin seed lifecycle (user-selected)

- **D-01:** **`make seed-admin` is the only entry point.** Backend startup does NOT auto-seed admins. The Phase 1 placeholder Make target gets filled in: `docker compose exec -T backend uv run python -m app.seed.run admin` (mirrors CRM's `app.seed.run` module). Demo walkthrough flow: `make demo` → `make migrate` (already chains migrate-backend + migrate-crm via Phase 2 D-04 pattern) → `make seed` (already chains `seed-crm` + `seed-admin`). No new top-level Make target name is added; Phase 1's `seed-admin` placeholder is filled, and the existing `seed: seed-crm seed-admin` chain just works.
- **D-02:** **Idempotency = upsert (re-hash on every call).** Every `make seed-admin` invocation reads `ADMIN_EMAIL` and `ADMIN_PASSWORD` from `.env`, re-hashes the password with argon2-cffi, and either INSERTs (if no row matches `ADMIN_EMAIL`) or UPDATEs the existing row's `password_hash` (if one exists). Lookup key = `ADMIN_EMAIL`. Rotation story: `vim .env && make seed-admin` — directly serves FORK_CHECKLIST §2.
- **D-03 (consequence):** **`ADMIN_EMAIL` change does not GC orphans.** If a developer changes `ADMIN_EMAIL` in `.env` after a previous seed, the old admin row stays in DB; `make seed-admin` creates a new row matching the new email. Documented as expected behaviour; v2 admin-management UI (FUT-03) handles cleanup. Out of scope here.

### Production secret enforcement (user-selected)

- **D-04:** **Three secrets gated in Phase 3:** `JWT_SECRET`, `ADMIN_PASSWORD`, `OPENAI_API_KEY`. Phase 4 will add `CHATKIT_DOMAIN_KEY` to the same validator when it owns ChatKit configuration (cleaner phase boundary; one-line addition). `GRAFANA_ADMIN_PASSWORD` is Grafana provisioning's concern (Phase 8), not the backend's.
- **D-05:** **Validator location: `Settings.@model_validator(mode='after')`** in `services/backend/app/settings.py`. Eager module-level `settings = Settings()` at import time (matches CRM `services/crm/app/config.py` pattern). The validator raises `ValueError` if `environment == 'production'` and any of the three gated secrets still equals its `.env.example` dev placeholder. Process exits non-zero before lifespan starts — Docker's HEALTHCHECK never sees a 200 from a misconfigured container.
- **D-06:** **`ENVIRONMENT` semantics:** `development` (default in `.env.example`) and `demo` skip the check entirely. Only `=production` triggers the gate. Rationale: `demo` mode is the local laptop / hosted-demo profile that intentionally ships with dev defaults; `production` is the per-client commercial-fork posture where rotation is mandatory. Settings field: `environment: Literal['development', 'demo', 'production'] = 'development'`.
- **D-07:** **What counts as "default": exact-string match.** A hardcoded `_DEV_DEFAULTS` dict in `app/settings.py` maps field name → exact dev-default placeholder string from `.env.example`:
  ```python
  _DEV_DEFAULTS = {
      "jwt_secret": "dev-secret-change-me",
      "admin_password": "admin-change-me",
      "openai_api_key": "sk-REPLACE-ME",
  }
  ```
  The module docstring calls out that `_DEV_DEFAULTS` and `.env.example` placeholders are a small lockstep — when one updates, the other updates. Substring matching (e.g. `'change-me' in value`) is rejected as too brittle. Phase 4 adds `chatkit_domain_key: "domain_pk_local_dev"` to the dict.

### Claude's Discretion

The user did not select these gray areas — researcher and planner pick concrete details aligned with the locked decisions above and the CRM precedent.

- **D-08 (delegated):** **Models scope = full 7-model schema in Phase 3, single Alembic migration.** ROADMAP SC2 ("Every persisted model has `org_id` ... `alembic upgrade head` from an empty DB creates the schema cleanly") explicitly mandates the full BEND-03 set in Phase 3. Schema for each (canonical from `ARCHITECTURE.md` §3.5):
  - `admin_users` — id (UUID), email (unique), password_hash, created_at, last_login_at, org_id
  - `agent_configs` — id (UUID), key (unique: 'triage' | 'order' | 'catalog' | 'returns'), display_name, model, instructions, updated_at, updated_by_admin_id (FK admin_users.id, nullable), org_id. Phase 5 seeds the 4 default rows; Phase 3 ships the table empty.
  - `conversations` — id (UUID, also used as ChatKit thread_id), user_name, created_at, ended_at (nullable), last_activity_at, title (nullable), org_id
  - `turns` — id, conversation_id (FK), agent_name, role ('user'|'assistant'), content, started_at, completed_at (nullable), duration_ms (nullable), input_tokens / output_tokens / total_tokens / reasoning_tokens (nullable), model (nullable), org_id
  - `tool_calls` — id, turn_id (FK), tool_name, arguments_json (JSONB), result_json (JSONB nullable), started_at, completed_at, duration_ms, error (nullable), org_id
  - `chatkit_threads` — id (str, ChatKit thread ID = conversations.id), user_id (str, = user_name in single-tenant), created_at, data (JSONB), org_id. Two-table strategy intentional per ARCHITECTURE §3.5 (ChatKit's "prefer JSON serialization" guidance).
  - `chatkit_items` — id (str), thread_id (str, FK chatkit_threads.id), user_id (str), created_at, data (JSONB), org_id.
  All UUIDs default to `uuid.uuid4()`; `org_id` defaults to `SINGLE_TENANT_ORG_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")` per ADR 0001 (same constant the CRM uses — coordinated edit if it ever changes). Composite `(org_id, id)` index per ADR.

- **D-09 (delegated):** **JWT lifecycle: stateless 12h, no refresh, no denylist.**
  - Algorithm: HS256, secret = `settings.jwt_secret.get_secret_value()`, TTL = `settings.jwt_ttl_seconds` (default 12h from `.env.example`).
  - Payload: `{sub: admin_user.id (str UUID), email: admin_user.email, iat: <unix>, exp: iat + ttl}`. No `typ`, no nested claims.
  - Refresh: stateless. Token expires → admin re-logs in. No sliding refresh, no refresh-token pair. Rationale: simplest; admin sessions are short-lived in the demo; matches "no over-engineering" project posture.
  - Logout: stateless. `POST /api/admin/auth/logout` returns 204; client discards the token. No DB write, no Redis denylist. Rationale: single-worker uvicorn (BEND-07, Pitfall #3) means no distributed revocation problem in v1; FORK_CHECKLIST §2 calls out Redis denylist as a fork concern.
  - On valid login: update `admin_users.last_login_at = utcnow()`. (Useful for the Phase 7 admin "logged in as" UI; cheap to write here.)

- **D-10 (delegated):** **Phase 3 admin REST surface = `/auth/*` only.**
  - `POST /api/admin/auth/login` — body `{email, password}`, returns `{access_token, expires_at}` on success, 401 on bad creds. Argon2 verify; constant-time comparison via argon2-cffi default.
  - `POST /api/admin/auth/logout` — returns 204; stateless (see D-09).
  - `GET /api/admin/auth/me` — returns the authenticated `AdminUser` (id, email, created_at, last_login_at; never password_hash).
  - **Auth dependency `Depends(get_current_admin)` is added as a router-level dep** on the `/api/admin` router (everything except `/auth/login`). Phase 6 mounts conversations/agents/stats sub-routers under the same `/api/admin` prefix and inherits the 401 guard automatically with no extra wiring. SC4's "every `/api/admin/*` returns 401 without a valid bearer" is satisfied by hitting `/api/admin/auth/me` without a token in tests.

- **D-11 (delegated):** **Logging shape: structlog + 3 contextvar slots pre-staged.**
  - Library: `structlog` configured to emit JSON to stdout in Phase 3 (matches `Settings.log_format='json'` default); console renderer available via `LOG_FORMAT=console` for dev iteration if developers prefer.
  - Correlation slots (contextvars):
    - `request_id` — UUIDv7, set by ASGI middleware on every HTTP request; appears on every log line in Phase 3.
    - `conversation_id` — set by Phase 4's ChatKit handler; pre-staged as a `Optional[str]` contextvar so structlog includes it when set, omits when None.
    - `turn_id` — set by Phase 5's `PersistRunHooks.on_agent_start`; same pre-stage pattern.
  - Every Phase 3 log line carries: `timestamp, level, request_id, message` plus any fields the call site adds. Phase 4/5 lines additionally carry `conversation_id` and `turn_id`. **No retrofit needed in Phase 4/5** — they just `logger.bind()` or set the contextvar.

- **D-12 (delegated):** **Metrics surface: HTTP-auto + custom collectors with zero values.**
  - `prometheus-fastapi-instrumentator` for stock HTTP metrics (request count, duration, in-progress, etc.).
  - Custom `prometheus_client` collectors registered at lifespan startup:
    - `db_pool_in_use` — Gauge, populated by a poll every N seconds from the engine pool stats. (Live in Phase 3.)
    - `ai_turn_duration_seconds` — Histogram, labels `[agent]`, buckets per ARCHITECTURE §7.2. **Registered with zero observations in Phase 3.** Phase 5 RunHooks observes real values.
    - `ai_tool_call_duration_seconds` — Histogram, labels `[tool, status]`, buckets per ARCHITECTURE §7.2. Same zero-observation pattern.
    - `conversations_total` — Counter. Same pattern.
    - `turns_total` — Counter, labels `[agent]`. Same pattern.
    - `tool_calls_total` — Counter, labels `[tool, status]`. Same pattern.
  - **Why register with zero values:** Pitfall #18 (Grafana cold-start) — every panel finds its metric immediately with no `noValue` "no data" message, even before Phase 5 lands. The Grafana dashboard provisioned in Phase 8 just works against a fresh demo on Phase 3 code.
  - `/metrics` endpoint mounted on the same FastAPI app at the canonical path.

- **D-13 (delegated):** **App factory shape: module-level `app = FastAPI(lifespan=lifespan)`.** Matches CRM precedent (`services/crm/app/main.py`). No `def create_app()` factory function in v1. `TestClient(app)` works directly. Rationale: fork-cleanliness (every service has the same shape); avoids the testing-fixture complexity a factory introduces; the user is explicit elsewhere about not over-abstracting.

- **D-14 (delegated):** **DB session pattern mirrored from CRM exactly.** `services/backend/app/db.py` ships:
  - `get_sessionmaker(request: Request) -> async_sessionmaker[AsyncSession]` reading from `request.app.state.sessionmaker` (set in lifespan).
  - `get_session(...)` async-generator dep with commit-on-success / rollback-on-exception (Pitfall #8 mitigation).
  - `SessionDep = Annotated[AsyncSession, Depends(get_session)]` type alias every router endpoint uses.
  - Pool sizing: `pool_size=10, max_overflow=5, pool_pre_ping=True` (matches CRM; tune in Phase 8 only if metrics show pool pressure).
  - WebSocket session pattern (Pitfall #8 trap #3) is **not** addressed in Phase 3 — Phase 6 introduces the WS handler and is responsible for acquire-and-release-per-event semantics.

- **D-15 (delegated):** **Backend Alembic mirrors CRM `alembic/env.py` recipe.** Same 4 Pitfall #9 mitigations:
  1. Explicit model imports via `app.persistence.models` package — `app/persistence/models/__init__.py` re-exports every model module (mirrors CRM `services/crm/app/models/__init__.py`).
  2. `assert len(target_metadata.tables) > 0` after import block.
  3. `NullPool` in `async_engine_from_config`.
  4. `os.environ["BACKEND_DATABASE_URL"]` read directly + `%`-escape before `config.set_main_option`.
  Run out-of-process from `make migrate-backend` (placeholder fill: `docker compose exec -T backend uv run alembic upgrade head`). Add `make migrate-backend-revision MSG="..."` mirror of CRM's `migrate-crm-revision`.

- **D-16 (delegated):** **Test posture mirrors CRM (Phase 2 D-15).**
  - pytest + httpx `AsyncClient` against the FastAPI app in `services/backend/tests/`.
  - **Add `BACKEND_TEST_DATABASE_URL` to `.env.example`** (mirrors `CRM_TEST_DATABASE_URL`); `infra/postgres/init.sql` (Phase 2 file) gets a new `CREATE DATABASE agentkit_test` line.
  - Test scope for Phase 3:
    - Unit: settings validator (prod-secret guard fires when expected, skips in dev/demo), JWT encode/decode round-trip, password hash/verify, model field shapes carry org_id default.
    - Integration: `make seed-admin` against a real Postgres yields the expected row; login flow returns a usable JWT; `/api/admin/auth/me` with a valid token returns the seeded admin; without a token returns 401; with a wrong token returns 401.
    - Migration smoke: `alembic upgrade head` from empty DB succeeds and `len(target_metadata.tables) == 7`.
  - Conform to existing `services/backend/tests/conftest.py` placeholder pattern — Phase 3 is the first phase to fill it with real fixtures.

- **D-17 (delegated):** **Backend dependency additions to `pyproject.toml`** (locked by STACK.md pins):
  - Runtime: `sqlalchemy>=2.0,<3`, `asyncpg>=0.31`, `alembic>=1.18,<2`, `pydantic-settings>=2.10`, `argon2-cffi>=23`, `pyjwt>=2.10`, `structlog>=25`, `prometheus-client>=0.21`, `prometheus-fastapi-instrumentator>=7`.
  - Dev (already has `pytest`, `pytest-asyncio`, `ruff`, `mypy`, `httpx`): no new dev deps unless tests need them (e.g. `polyfactory` is optional, mirroring CRM Phase 2).
  - Pitfall F lockstep: `.pre-commit-config.yaml` Ruff version stays in sync with `pyproject.toml`.
  - Mypy override block (currently empty in Phase 1): add entries for `prometheus_fastapi_instrumentator.*` if it lacks bundled stubs.

- **D-18 (delegated):** **`.env.example` updates required by Phase 3** (the only spec edits Phase 3 makes):
  - Activate the commented `BACKEND_DATABASE_URL=...` line at line 19 (drop the `#`). Wording in the comment changes from "keeps the BACKEND_* line commented until BEND-02 lands" to "Phase 3 (BEND-02) — active. Reads via pydantic-settings into `Settings.backend_database_url`."
  - Add `BACKEND_TEST_DATABASE_URL=postgresql+asyncpg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@${POSTGRES_HOST}:${POSTGRES_PORT}/${POSTGRES_DB}_test` immediately after, mirroring `CRM_TEST_DATABASE_URL`.
  - Activate `REDIS_URL=redis://${REDIS_HOST}:${REDIS_PORT}/0` (drop the `#`) — Phase 3 doesn't use it yet, but Settings field `redis_url: RedisDsn | None = None` is pre-staged so Phase 5/6 can flip the env value without a Settings change. Comment updated: "Phase 3 wires `Settings.redis_url`; Phase 5+ uses it."
  - **`infra/postgres/init.sql`** (Phase 2 file) gets two extra `CREATE DATABASE` lines: `agentkit` (production backend DB) and `agentkit_test` (integration test DB). The CRM databases stay; this is additive.

- **D-19 (delegated):** **HEALTHCHECK switch from `/health` to `/ready` once Postgres is wired.** Phase 1 stub `/ready` returns the same as `/health`. Phase 3's `/ready` performs `SELECT 1` against the backend Postgres pool and returns 503 when the pool is empty or the query fails. Backend Dockerfile `HEALTHCHECK` line is updated to probe `/ready` instead of `/health` (matches the calcified-from-day-one Phase 1 plan; Phase 1 main.py docstring explicitly anticipated this switch).

### Folded Todos
None — no pending todos matched this phase (todo-match-phase ran clean).

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project-level (must-read)
- `.planning/PROJECT.md` — Locked stack, key decisions, conventions, out-of-scope. Backend foundations + admin auth context: §"Active" requirements (rows 4, 5, 6 of the active list); §"Constraints" (Tech stack — backend, data, auth — admin); §"Key Decisions" (Backend DB is source of truth, REST default + WS for live-stream, single-tenant, no CI in v1).
- `.planning/REQUIREMENTS.md` — Phase 3 maps to: **BEND-01, BEND-02, BEND-03, BEND-04, BEND-05, BEND-06, BEND-07, BEND-08, AUTH-01, AUTH-02, AUTH-03, AUTH-04** (12 requirements). AUTH-05 / AUTH-06 are Phase 6/7 (admin FE wiring) — out of scope here.
- `.planning/ROADMAP.md` §"Phase 3: Backend Foundations + Admin Auth" — Goal, 5 success criteria, guardrails referencing PITFALLS #8, #9, #13, #21.
- `CLAUDE.md` — Convention summary; the "Conventions" section is authoritative ("`org_id` on every persistence model from day one"; "Don't wrap ChatKit / Agents SDK primitives — allowed wrappers are exactly: the `Store` impl, `function_tool` definitions for the dummy CRM, the `RequestContext` dataclass, and `AdminUserAdminAuthService`"; "Backend Postgres is the source of truth for conversations"; "Single-worker uvicorn in v1"; "argon2-cffi (avoid passlib / python-jose); PyJWT").

### Stack & architecture (must-read for planner)
- `.planning/research/STACK.md` §"Core Technologies — Main Backend":
  - Python 3.13, FastAPI 0.136 (already in `services/backend/pyproject.toml`)
  - SQLAlchemy 2.0 async + asyncpg 0.31 + Alembic 1.18 (Phase 3 adds these to `services/backend/pyproject.toml`)
  - pydantic-settings 2.10 (already used in CRM; Phase 3 ports the pattern)
  - argon2-cffi (NOT passlib), PyJWT (NOT python-jose) — locked by §"What NOT to Use"
  - structlog (JSON), prometheus-client + prometheus-fastapi-instrumentator
- `.planning/research/ARCHITECTURE.md`:
  - §3.1 — Module shape (the `app/main.py`, `app/api/`, `app/auth/`, `app/persistence/`, `app/obs/`, `app/seed/` layout Phase 3 produces)
  - §3.5 — Persistence layer: canonical schema for the 7 models (Conversation, Turn, ToolCall, AgentConfig, AdminUser, ChatKitThreadRow, ChatKitItemRow); two-table strategy rationale (chatkit_threads + chatkit_items as JSONB blobs alongside normalised tables); Repository + Service pattern (with a "no service layer that just calls one repo" caveat).
  - §3.8 — Auth: JWT bearer pattern; "Per-conversation user identity = the name string captured pre-chat" (forward-looking — Phase 4).
  - §3.9 — Settings: canonical `Settings(BaseSettings)` field shape (database_url, openai_api_key, jwt_secret, jwt_ttl_hours, bootstrap_admin_email, bootstrap_admin_password, log_level, log_format) — Phase 3 implements.
  - §7.1 — Structured logging: structlog config, request_id contextvar, per-line shape.
  - §7.2 — Prometheus metrics: canonical histogram/counter definitions (TURN_DURATION, TOOL_CALL_DURATION, CONVERSATIONS_TOTAL, TURNS_TOTAL, TOOL_CALLS_TOTAL, HTTP_REQUEST_DURATION) — Phase 3 registers all of these (with zero values for the AI-related ones).
- `.planning/research/PITFALLS.md`:
  - **#3** Multi-worker uvicorn breaks WS pub/sub — Phase 3 pins `--workers 1` per BEND-07; documented comment in CMD or Compose.
  - **#8** SQLAlchemy session lifecycle — Phase 3 mirrors CRM's request-scoped pattern; pool gauge surfaced via `/metrics`.
  - **#9** Alembic async migration setup — 4 mitigations, mirrored from `services/crm/alembic/env.py`.
  - **#13** Seeded-admin / single-tenant lock-in — admin in DB, `org_id` everywhere via ADR 0001, startup refuses dev secrets in production.
  - **#18** Grafana cold-start — Phase 3 registers all observability collectors with zero values so Phase 8's Grafana dashboard never shows "no data" panels.
  - **#21** `.env` hygiene — `.env.example` is the only config source; pydantic-settings reads from `.env`; refuses to start with missing required vars (eager `Settings()`).
  - **#26** demo-vs-production posture (forward-looking) — Phase 3's prod-secret validator implements the first half of this.
- `.planning/research/SUMMARY.md` — Cross-cutting research synthesis.
- `.planning/research/FEATURES.md` — Feature matrix (admin authentication row).

### Phase 1 carry-forward (locked)
- `.planning/phases/01-foundation-build-harness/01-CONTEXT.md` — Locked decisions Phase 3 inherits:
  - D-02 service-stub-shape (Phase 1 minimal `/health` + `/ready`; Phase 3 wires `/ready` to probe Postgres + flips Dockerfile HEALTHCHECK to `/ready`)
  - D-04 production-shape Dockerfile (already shipped; Phase 3 just adds runtime deps via `pyproject.toml`)
  - D-07 hyphenated `<action>-<service>` Make-target naming (Phase 3 fills `migrate-backend` + `seed-admin` placeholders, adds `migrate-backend-revision`)
  - D-08 container-as-canonical-execution (Phase 3 runs Alembic + seed via `docker compose exec -T backend …`)
  - D-12 `org_id` ADR — first time enforced; every Phase 3 model carries it
- `.planning/phases/02-dummy-crm-service-seed/02-CONTEXT.md` — Locked Phase 2 decisions Phase 3 mirrors:
  - D-04..D-07 seed pattern → Phase 3's `make seed-admin` follows the same shape (Make target only; idempotent; wipes-and-reseeds NOT applicable here, but the upsert pattern is the equivalent for a single-row seed)
  - D-14 `infra/postgres/init.sql` — Phase 3 extends with `CREATE DATABASE agentkit` + `agentkit_test` lines
  - D-15 test posture — Phase 3 mirrors (pytest + httpx AsyncClient + Postgres testcontainer or separate `_test` DB)
  - D-16 mypy override / Ruff lockstep — Phase 3 inherits, adds entries for any Phase 3 deps lacking stubs

### Conventions and operational context
- `docs/adr/0001-org-id-convention.md` — **`org_id` column shape** (`Mapped[uuid.UUID]` with index, single-tenant default = `00000000-0000-0000-0000-000000000001`, composite `(org_id, id)` index, migration pattern for forks). **First enforcement in Phase 3** (Phase 7 of the ADR explicitly says "first enforcement in Phase 3 (BEND-03)"). Every Phase 3 model carries it.
- `FORK_CHECKLIST.md` §2 "Rotate secrets" — Phase 3's `make seed-admin` upsert idempotency (D-02) directly serves this checklist item: `vim .env && make seed-admin` rotates the admin password mechanically. Phase 3 may add a one-line clarification note to FORK_CHECKLIST §2 if the upsert behaviour isn't already documented.
- `docs/testing/llm-mocking.md` — Phase 1 strategy doc; not applicable to Phase 3 (no LLM in backend yet; agents land in Phase 5).
- `docs/branching.md` — Phase 1 trunk policy; Phase 3 work follows.

### Reference material (read-only — do not modify)
- `PROJECT_KICKOFF.md` (repo root) — Original kickoff: §"Auth" ("Admin access uses JWT, with a seeded admin user (credentials provisioned via env)"); §"Required screens" Login screen.

### Operational state files
- `.env.example` — Phase 3 activates `BACKEND_DATABASE_URL` (line 19, currently commented), adds `BACKEND_TEST_DATABASE_URL` (mirrors `CRM_TEST_DATABASE_URL`), activates `REDIS_URL` (line 31, currently commented but pre-staged). Reads via `pydantic-settings` into `Settings`. Backend startup MUST refuse to boot in production with default JWT_SECRET / ADMIN_PASSWORD / OPENAI_API_KEY (D-04..D-07).
- `docker-compose.yml` — `backend` service block already present (Phase 1) with `depends_on: postgres: service_healthy + redis: service_started`. Phase 3 may add a healthcheck definition mirroring the CRM block's shape; the Dockerfile HEALTHCHECK already covers liveness, but a Compose-level healthcheck pinned to `/ready` is more defensible after Phase 3 wires real readiness.
- `docker-compose.override.yml` — dev overlay for `backend` already wires bind mounts + `uv run uvicorn ... --reload` (Phase 1 CR-01 fix). Phase 3 work runs primarily against `make demo` until DEF-01-01 (Phase 1 deferred) is resolved in Phase 8.
- `Makefile` — Phase 1 already has placeholder `migrate-backend` (line "[Phase 1] Placeholder — implementation lands in Phase 3 (BEND-02)") and `seed-admin` (line "[Phase 1] Placeholder — implementation lands in Phase 3 (AUTH-01)"). Phase 3 fills these. Phase 3 adds **one new target**: `migrate-backend-revision MSG="..."` mirror of `migrate-crm-revision`. Existing `migrate: migrate-backend migrate-crm` and `seed: seed-crm seed-admin` chains just work once placeholders are filled.
- `services/backend/pyproject.toml` — Phase 1 stub deps are `fastapi>=0.136,<0.137`, `uvicorn[standard]`. Phase 3 adds runtime deps per D-17. Pre-staged mypy override block (currently empty) gets entries for any Phase 3 deps lacking stubs.
- `services/backend/Dockerfile` — production-shape multi-stage already includes `uv` in runtime (Phase 1 CR-01 fix). No structural changes; Phase 3 just adds runtime deps via `pyproject.toml` so `uv sync --frozen --no-dev` resolves them. HEALTHCHECK line flips from `/health` to `/ready` per D-19.
- `services/backend/alembic/` — **does not exist yet**. Phase 3 creates `alembic.ini` + `alembic/env.py` + `alembic/versions/` mirroring the CRM layout. First migration creates the 7 models from D-08.
- `services/backend/app/` — Phase 1 ships only `__init__.py` + `main.py` (28 lines). Phase 3 creates the full `app/` tree per ARCHITECTURE.md §3.1: `settings.py`, `db.py`, `auth/`, `persistence/{base.py,models/}`, `api/admin/auth.py`, `api/deps.py`, `obs/{logging.py,metrics.py}`, `seed/{run.py,admin.py}`. ChatKit/agents/crm/pubsub directories are NOT created in Phase 3 (Phase 4/5 owns them).

### Locked decisions (carrying forward — do NOT re-litigate during planning)
- Stack pins: SQLAlchemy 2.0.49, asyncpg 0.31, Alembic 1.18 (STACK.md)
- argon2-cffi for password hashing; PyJWT for JWT — explicit avoid-list excludes passlib + python-jose (CLAUDE.md, STACK.md "What NOT to Use")
- pydantic-settings is the ONLY config read mechanism; `.env` is the ONLY config file (CLAUDE.md, FOUND-04)
- `org_id` on every persistence model from day one — single-tenant sentinel = `00000000-0000-0000-0000-000000000001` (ADR 0001; same constant the CRM uses — coordinated edit if it ever changes)
- Backend Postgres is the source of truth for conversations — ChatKit hosted state is treated as transport (PROJECT.md "Key Decisions"; ARCHITECTURE §1)
- Single-worker uvicorn in v1; pinned with documented comment (BEND-07, Pitfall #3)
- Don't wrap ChatKit / Agents SDK primitives — allowed wrappers are exactly: the `Store` impl, `function_tool` defs, `RequestContext` dataclass, and `AdminAuthService` (CLAUDE.md "Conventions"; Pitfall #2)
- REST default; WebSocket only for the admin live-stream; admin REST under `/api/admin/*` with JWT bearer (PROJECT.md "Constraints"; CLAUDE.md "Conventions")
- Per-service self-containment — identical-but-duplicated Ruff/mypy configs (Phase 1 D; ARCHITECTURE.md §"Shared linting / formatting")
- Container as canonical execution environment — every Phase 3 dev/ops command runs via `docker compose exec -T backend …` (Phase 1 D-08)
- `make demo` is the primary dev path; `make dev` requires `uv` in runtime image (Phase 1 DEF-01-01 deferred to Phase 8)

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- **`services/crm/app/main.py`** (Phase 2 production code) — canonical lifespan + module-level `app = FastAPI(lifespan=lifespan)` pattern. Phase 3 mirrors structure: `@asynccontextmanager` lifespan builds engine + sessionmaker, binds to `app.state`, disposes engine on shutdown (best-effort with try/except logging warning per WR-08). Add Prometheus collector registration to the startup half (Phase 3-specific addition).
- **`services/crm/app/config.py`** — canonical pydantic-settings pattern: `BaseSettings` subclass with `SettingsConfigDict(env_file=".env", extra="ignore")`, eager module-level `settings = Settings()`. Phase 3 mirrors structure; the `extra="ignore"` is critical because `.env` contains all phases' vars and the backend's Settings only declares the ones it owns.
- **`services/crm/app/db.py`** — canonical async session dep: `get_sessionmaker(request)` reads from `request.app.state.sessionmaker`; `get_session(...)` async-generator with commit-on-success / rollback-on-exception; `SessionDep` type alias. Phase 3 ports verbatim (one-file copy with renaming where needed).
- **`services/crm/alembic/env.py`** — canonical Alembic env applying all 4 Pitfall #9 mitigations. Phase 3 ports verbatim, swapping `app.models import …` for `app.persistence.models import …` and `CRM_DATABASE_URL` for `BACKEND_DATABASE_URL`.
- **`services/crm/app/models/base.py`** — canonical `Base(DeclarativeBase)` + `SINGLE_TENANT_ORG_ID` sentinel pattern. Phase 3 ships its OWN Base under `services/backend/app/persistence/base.py` — Pitfall #14 demands separate `Base.metadata` per service; the seam is verified by `services/crm/tests/test_no_backend_import.py` (Phase 2 plan 10) and a mirror should be added on the backend side.
- **`services/crm/app/models/__init__.py`** — re-export pattern that triggers explicit model imports for Alembic autogenerate. Phase 3 mirrors at `services/backend/app/persistence/models/__init__.py`.
- **`services/crm/app/seed/`** + `services/crm/Makefile` `seed-crm` target shape — concrete blueprint for Phase 3's `app.seed` module + `seed-admin` Make target (D-01).
- **`services/crm/Dockerfile`** — production-shape multi-stage with runtime `uv` (Phase 1 CR-01 fix). Phase 3's existing `services/backend/Dockerfile` already mirrors this; only the HEALTHCHECK line changes (D-19).
- **`services/backend/app/main.py`** (Phase 1 stub) — 28-line stub with `/health` + `/ready` (returning 200). Phase 3 replaces with full lifespan-managed app, **keeping the `/health` + `/ready` route names** (the stub's docstring explicitly anticipates Phase 3 wiring `/ready` to a real probe).
- **`services/backend/Dockerfile`** — production-shape multi-stage already in place; Phase 3 only adds deps via `pyproject.toml` (D-17) and flips HEALTHCHECK to `/ready` (D-19).
- **`services/backend/tests/conftest.py`** — placeholder ("Phase 3+ adds real fixtures"). Phase 3 fills with Postgres testcontainer or `agentkit_test` DB fixture, async session fixture, and an `httpx.AsyncClient` against the FastAPI app fixture.
- **`services/backend/tests/test_health.py`** — pattern for endpoint smoke tests. Phase 3 mirrors for `/api/admin/auth/login`, `/api/admin/auth/me`, `/ready` real Postgres probe, `/metrics` smoke.

### Established Patterns
- **`/health` (liveness) + `/ready` (readiness) split** — Phase 1 stub set the names; Phase 3 wires the real readiness probe (Postgres `SELECT 1` against the pool). Dockerfile HEALTHCHECK flips from `/health` to `/ready` (D-19).
- **`docker compose exec -T <svc> uv run <cmd>`** — canonical execution environment. Phase 3 keeps it working; `migrate-backend`, `seed-admin`, `migrate-backend-revision`, `lint-backend`, `test-backend`, `fmt-backend` all delegate via this.
- **Identical-but-duplicated Ruff + mypy lockstep** (Phase 1 Pitfall F) — when adding deps, the per-service `pyproject.toml` and root `.pre-commit-config.yaml` must stay in sync. Phase 3 may need to add Ruff config for new modules (none expected — same `select = ["E", "F", "I", "UP", "B"]` posture).
- **`org_id` column shape** (ADR 0001) — `Mapped[uuid.UUID]` with `default=SINGLE_TENANT_ORG_ID, index=True` plus composite `(org_id, id)` index. CRM's `services/crm/app/models/customer.py` is the canonical example. Phase 3 applies to all 7 backend models.
- **No top-level `packages/shared/`** — Phase 3 introduces no shared types. Admin frontend (Phase 7) hand-writes matching TS types in `src/lib/api.ts`.
- **`.PHONY` Make targets, hyphenated `<action>-<service>`** (Phase 1 D-07) — Phase 3 fills `migrate-backend`, `seed-admin` placeholders; adds `migrate-backend-revision MSG="..."` (mirror of `migrate-crm-revision`).
- **Two-network compose topology (`app` + `data`)** — backend bridges both per Phase 2 docker-compose.yml; Phase 3 changes nothing in compose.yml (the backend service block is already wired).

### Integration Points
- **`backend:8000` internal / `localhost:8000` external** — already wired in `docker-compose.yml`. Phase 5 backend tools resolve `crm:8000` over the `app` network (out of Phase 3 scope; Phase 3 doesn't talk to CRM yet).
- **`infra/postgres/init.sql`** (Phase 2 file) — currently creates `agentkit_crm` + `agentkit_crm_test`. Phase 3 adds `CREATE DATABASE agentkit` + `agentkit_test` (D-18). The `agentkit` DB matches `POSTGRES_DB` (already declared in Phase 1 `.env.example`); Phase 1 deliberately created the cluster but did not connect a service to it.
- **`env_file: .env`** — already wired on the `backend` service. Phase 3 reads `BACKEND_DATABASE_URL`, `JWT_SECRET`, `JWT_TTL_SECONDS`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ENVIRONMENT`, `OPENAI_API_KEY`, `LOG_LEVEL`, `LOG_FORMAT`, `REDIS_URL` (pre-staged) via `pydantic-settings`.
- **`Makefile` lifecycle entries** — Phase 1's `dev-backend`, `lint-backend`, `fmt-backend`, `test-backend` already exist and call into the container. Phase 3 must keep them green — adding deps means the `dev` overlay's `uv run uvicorn` starts cleanly with the new packages (Pattern 7 from Phase 2 RESEARCH applies: rebuild the backend image after deps change so the runtime venv contains them, then dev overlay's `uv sync --frozen --extra dev` is a no-op).
- **Pre-commit hooks** — Ruff lockstep enforced; new files in `services/backend/app/` and `services/backend/alembic/` must pass `make lint-backend` before commit.
- **Phase 4 hand-off:** Phase 3 ships `chatkit_threads` + `chatkit_items` table schemas (empty). Phase 4 implements `PgChatKitStore(Store)` against these tables — the Store contract is the only write path. Phase 3 must NOT pre-stage any Store-write logic.
- **Phase 5 hand-off:** Phase 3 ships `conversations`, `turns`, `tool_calls`, `agent_configs` schemas (empty). Phase 5 implements `PersistRunHooks` writing to these tables and seeds the 4 default `agent_configs` rows. Phase 3 must NOT pre-stage RunHooks logic or `agent_configs` seed data.
- **Phase 6 hand-off:** Phase 3's `Depends(get_current_admin)` router-level dep on `/api/admin` means Phase 6's `/conversations`, `/agents`, `/stats` sub-routers inherit the 401 guard for free.
- **Phase 7 hand-off:** Admin frontend (AUTH-05 / AUTH-06) consumes `POST /api/admin/auth/login` (returns `{access_token, expires_at}`), `GET /api/admin/auth/me`, `POST /api/admin/auth/logout`. Frontend stores token in `localStorage`; backend treats every request stateless. No server-side login state to manage.

</code_context>

<specifics>
## Specific Ideas

- **User explicitly chose `make seed-admin` Make-target-only (no lifespan auto-seed)** — matches `seed-crm` pattern from Phase 2; the demo walkthrough flow is `make demo` → `make migrate` → `make seed`. Backend startup does NOT seed admins. The Phase 1 placeholder gets filled with `docker compose exec -T backend uv run python -m app.seed.run admin`.
- **User explicitly chose upsert idempotency for the admin seed** — re-hash from `.env` on every `make seed-admin` call, write by `ADMIN_EMAIL` key. Rotation story = `vim .env && make seed-admin`. Directly serves FORK_CHECKLIST §2 secret rotation.
- **User explicitly gated three secrets in Phase 3's prod-secret validator** — `JWT_SECRET`, `ADMIN_PASSWORD`, `OPENAI_API_KEY`. `CHATKIT_DOMAIN_KEY` is **deliberately deferred to Phase 4** (cleaner phase boundary; one-line addition to the `_DEV_DEFAULTS` dict). `GRAFANA_ADMIN_PASSWORD` is Grafana provisioning's concern (Phase 8), not the backend's.
- **User explicitly chose `@model_validator(mode='after')` location for the validator** (after clarification turn) — matches CRM's eager `settings = Settings()` pattern. Process exits non-zero before lifespan starts when the gate trips in production.
- **User explicitly chose exact-string match against `.env.example` placeholders** — a hardcoded `_DEV_DEFAULTS` dict in `app/settings.py` is the canonical source. Substring matching is rejected as too brittle. Lockstep with `.env.example` is documented in the module docstring.
- **`ENVIRONMENT` semantics: only `=production` triggers the gate.** `=development` (default) and `=demo` (the local-laptop / hosted-demo profile) skip the check.

</specifics>

<deferred>
## Deferred Ideas

### From this discussion
- **`CHATKIT_DOMAIN_KEY` prod-secret gate** → **Phase 4** (CHAT-06 owns ChatKit configuration). Phase 4 adds one entry to the `_DEV_DEFAULTS` dict in `app/settings.py`; no other validator changes.
- **`GRAFANA_ADMIN_PASSWORD` prod-secret gate** → **Phase 8** (TOOL-02 owns Grafana provisioning). The check belongs in Grafana provisioning config, not the backend's startup validator.
- **Sliding refresh / refresh-token pair** for admin JWT → not in v1. Stateless 12h TTL with re-login on expiry. v2 if multi-day admin sessions become a real demand.
- **Redis denylist for true logout** → not in v1. Stateless logout (client discards token) per D-09. Single-worker uvicorn (BEND-07) means no distributed revocation problem in v1; FORK_CHECKLIST §2 calls out Redis denylist as a fork concern when forks need real revocation.
- **Audit log for admin actions** (who edited which agent when) → v2 (FUT-03).
- **Multi-admin support** → v2. v1 ships single seeded admin per `ADMIN_EMAIL`.
- **`ADMIN_EMAIL` change wipes orphan admin rows** → v2 (FUT-03 admin-management UI). v1 leaves orphans alone; documented as expected.
- **Factory function `def create_app() -> FastAPI`** → not in v1. Module-level `app = FastAPI(lifespan=lifespan)` matches CRM precedent.
- **WebSocket session lifecycle pattern (Pitfall #8 trap #3)** → Phase 6 (when WS handler lands).
- **CRM HTTP client (`services/backend/app/crm/client.py` + `schemas.py`)** → Phase 5 (when agent tools land).
- **Real `agent_configs` seed data** (default models + instructions for triage / order / catalog / returns) → Phase 5 (agents own this).
- **Backend `/metrics` AI-related collector observations** → Phase 5 (PersistRunHooks). Phase 3 registers the collectors with zero values (Pitfall #18 mitigation).

### Implicit deferrals (already mapped in ROADMAP.md)
- ChatKit endpoints (`POST /api/chatkit`, `/session`, `/refresh`, attachments, `PgChatKitStore` write logic) — **Phase 4** (CHAT-01..CHAT-06)
- Agents SDK orchestration, `PersistRunHooks`, `ConversationBus`, dynamic model loading from `/v1/models` — **Phase 5** (AI-01..AI-10, OBS-01..OBS-05)
- Admin REST endpoints (`/conversations`, `/agents`, `/stats`) and admin WebSocket (`/ws/conversations/{id}`) — **Phase 6** (REST-01..REST-06, WS-01..WS-04)
- Admin frontend Login + JWT storage + auto-redirect (AUTH-05, AUTH-06) — **Phase 7**
- Prometheus + Grafana provisioning, dashboard JSON — **Phase 8** (TOOL-01..TOOL-05)
- Realistic demo seed (50+ conversations across 30 days) — **Phase 8** (POL-01..POL-02)

### Reviewed Todos (not folded)
None — no pending todos matched this phase (todo-match-phase ran clean).

</deferred>

---

*Phase: 03-backend-foundations-admin-auth*
*Context gathered: 2026-05-03*
