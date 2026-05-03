# Phase 3: Backend Foundations + Admin Auth - Pattern Map

**Mapped:** 2026-05-03
**Files analyzed:** 28 (new + modified)
**Analogs found:** 22 / 28 (auth helpers, structlog, prometheus collectors, alembic.ini have no direct analog — patterns sourced from project conventions in CLAUDE.md / .env.example / STACK.md instead)

---

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `services/backend/app/main.py` (REWRITE) | app entrypoint | request-response | `services/crm/app/main.py` | exact |
| `services/backend/app/settings.py` (NEW) | config | startup-validation | `services/crm/app/config.py` | role-match (extends with prod-secret validator) |
| `services/backend/app/db.py` (NEW) | infra/session | request-scoped | `services/crm/app/db.py` | exact (verbatim port) |
| `services/backend/app/persistence/base.py` (NEW) | model base | declarative | `services/crm/app/models/base.py` | exact |
| `services/backend/app/persistence/models/__init__.py` (NEW) | model index | re-export | `services/crm/app/models/__init__.py` | exact |
| `services/backend/app/persistence/models/admin_user.py` (NEW) | model | CRUD | `services/crm/app/models/customer.py` | exact (UUID PK + email unique + org_id) |
| `services/backend/app/persistence/models/agent_config.py` (NEW) | model | CRUD | `services/crm/app/models/customer.py` + `services/crm/app/models/order.py` (FK to admin) | role-match |
| `services/backend/app/persistence/models/conversation.py` (NEW) | model | CRUD | `services/crm/app/models/customer.py` | role-match |
| `services/backend/app/persistence/models/turn.py` (NEW) | model | CRUD | `services/crm/app/models/order.py` (FK + status enum + nullable timestamps) | role-match |
| `services/backend/app/persistence/models/tool_call.py` (NEW) | model | CRUD | `services/crm/app/models/order.py` (FK + JSONB extension) | role-match |
| `services/backend/app/persistence/models/chatkit_thread.py` (NEW) | model | CRUD | `services/crm/app/models/customer.py` (str PK shape — JSONB extension) | role-match |
| `services/backend/app/persistence/models/chatkit_item.py` (NEW) | model | CRUD | `services/crm/app/models/order.py` (FK shape — str PK + JSONB extension) | role-match |
| `services/backend/alembic/env.py` (NEW) | migration config | startup | `services/crm/alembic/env.py` | exact (verbatim port + URL var swap) |
| `services/backend/alembic.ini` (NEW) | migration config | static | `services/crm/alembic.ini` | exact |
| `services/backend/alembic/script.py.mako` (NEW) | migration template | static | `services/crm/alembic/script.py.mako` | exact |
| `services/backend/alembic/versions/{rev}_initial_backend_schema.py` (NEW) | migration | DDL | `services/crm/alembic/versions/be889354607d_initial_crm_schema.py` | role-match |
| `services/backend/app/seed/__init__.py` (NEW) | module init | static | `services/crm/app/seed/__init__.py` | exact |
| `services/backend/app/seed/run.py` (NEW) | CLI entrypoint | batch | `services/crm/app/seed/run.py` | role-match (single-row admin upsert vs wipe-and-reseed) |
| `services/backend/app/seed/admin.py` (NEW) | seed function | upsert | `services/crm/app/seed/customers.py` (function shape) | role-match |
| `services/backend/app/auth/passwords.py` (NEW) | utility | sync | NO ANALOG — argon2-cffi idioms | none (use STACK.md pin) |
| `services/backend/app/auth/jwt.py` (NEW) | utility | sync | NO ANALOG — PyJWT idioms | none (use STACK.md pin) |
| `services/backend/app/auth/dependencies.py` (NEW — `get_current_admin`) | FastAPI dep | request-response | `services/crm/app/db.py` (Annotated dep alias shape) | role-match |
| `services/backend/app/api/admin/auth.py` (NEW) | router | request-response | `services/crm/app/routers/customers.py` (router shape) + `services/crm/app/routers/products.py` (multi-endpoint) | role-match |
| `services/backend/app/api/deps.py` (NEW) | shared deps | request-response | NO ANALOG — Phase 3 first introduces shared admin deps | role-match (mirror SessionDep alias pattern) |
| `services/backend/app/api/admin/__init__.py` (NEW) | router index | re-export | `services/crm/app/routers/__init__.py` | exact |
| `services/backend/app/api/__init__.py` (NEW) | router root | re-export | `services/crm/app/routers/__init__.py` | role-match |
| `services/backend/app/obs/__init__.py` (NEW) | module init | static | `services/crm/app/seed/__init__.py` | role-match |
| `services/backend/app/obs/logging.py` (NEW — structlog + correlation ID) | observability | event-driven | NO ANALOG | none (use STACK.md + ARCHITECTURE §7.1) |
| `services/backend/app/obs/metrics.py` (NEW — prometheus collectors) | observability | event-driven | NO ANALOG | none (use STACK.md + ARCHITECTURE §7.2) |
| `services/backend/tests/conftest.py` (FILL placeholder) | test fixtures | request-response | `services/crm/tests/conftest.py` | exact (verbatim port + truncate-list edit) |
| `services/backend/tests/test_health.py` (KEEP, may extend `/ready`) | test | endpoint | `services/crm/tests/test_health.py` (keep + new readiness probe test) | exact |
| `services/backend/tests/test_auth_login.py` (NEW) | test | endpoint | `services/crm/tests/test_customers.py` (endpoint smoke shape) | role-match |
| `services/backend/tests/test_auth_me.py` (NEW) | test | endpoint | `services/crm/tests/test_customers.py` | role-match |
| `services/backend/tests/test_settings.py` (NEW — prod-secret guard) | test | unit | NO ANALOG | role-match (mirror unit-test shape from `services/crm/tests/test_seed.py`) |
| `services/backend/tests/test_passwords.py` (NEW) | test | unit | NO ANALOG | none |
| `services/backend/tests/test_jwt.py` (NEW) | test | unit | NO ANALOG | none |
| `services/backend/tests/test_seed_admin.py` (NEW — idempotency) | test | integration | `services/crm/tests/test_seed.py` (determinism shape; here = upsert idempotency shape) | role-match |
| `services/backend/tests/test_no_crm_import.py` (NEW — Pitfall #14 mirror) | test | static | `services/crm/tests/test_no_backend_import.py` | exact (mirror — swap "backend" ↔ "crm") |
| `services/backend/Dockerfile` (HEALTHCHECK edit only) | container | static | `services/crm/Dockerfile` lines 70-72 (already correct in CRM) | exact |
| `services/backend/pyproject.toml` (deps additions) | config | static | `services/crm/pyproject.toml` | exact (deps copy-and-prune, swap email-validator/faker for argon2/pyjwt/structlog/prom) |
| `Makefile` (fill placeholders + add `migrate-backend-revision`) | automation | static | `Makefile` lines 137-148 (existing CRM targets) | exact |
| `infra/postgres/init.sql` (add 2 CREATE DATABASE lines) | infra | DDL | `infra/postgres/init.sql` (existing CRM lines) | exact |
| `.env.example` (activate vars) | config | static | `.env.example` lines 21-23 (CRM_DATABASE_URL pattern) | exact |

---

## Pattern Assignments

### `services/backend/app/main.py` (REWRITE — app entrypoint, request-response)

**Analog:** `services/crm/app/main.py`

**Lifespan + module-level app pattern** (lines 13-52):
```python
from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from app.config import settings  # Phase 3: from app.settings import settings
# from app.routers import customers, health, orders, products, returns
# Phase 3 imports: app.api.admin (auth router), app.api.deps (health), app.obs (logging/metrics)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Startup — build the async engine + sessionmaker; bind to app.state.
    engine: AsyncEngine = create_async_engine(
        str(settings.crm_database_url),  # Phase 3: settings.backend_database_url
        echo=False,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=5,
    )
    app.state.engine = engine
    app.state.sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    yield
    # Shutdown — dispose the engine cleanly.
    # WR-08: best-effort dispose. If Postgres dies during shutdown (common during
    # `make clean`), engine.dispose() can raise and FastAPI then prints a noisy
    # traceback. The process is exiting anyway — log a warning and move on.
    try:
        await engine.dispose()
    except Exception:
        logger.warning("engine.dispose failed during shutdown", exc_info=True)


app = FastAPI(title="AgentKit CRM", lifespan=lifespan)  # Phase 3: title="AgentKit Backend"
```

**Project-specific deviations for Phase 3:**
- D-13: keep module-level `app = FastAPI(lifespan=lifespan)` shape; NO `def create_app()` factory.
- Add 4 startup steps inside the `lifespan` `# Startup` block, BEFORE `yield`:
  1. Configure structlog (call `app.obs.logging.configure_structlog(settings)`).
  2. Register Prometheus collectors (call `app.obs.metrics.register(app)` — registers `db_pool_in_use` Gauge + `ai_turn_duration_seconds` / `ai_tool_call_duration_seconds` / `conversations_total` / `turns_total` / `tool_calls_total` with zero values per D-12 + Pitfall #18).
  3. Mount `prometheus-fastapi-instrumentator` for stock HTTP metrics + `/metrics` endpoint.
  4. Add ASGI middleware that sets `request_id` contextvar (UUIDv7) before each request — D-11.
- Mount routers at `/api/admin/auth` (login/logout/me); the `/api/admin` parent applies `Depends(get_current_admin)` as a router-level dep so Phase 6 sub-routers inherit (D-10).
- Keep `/health` (liveness, no DB probe) and `/ready` (readiness, `SELECT 1` against the pool — D-19) routes mounted at root.
- Do NOT add ChatKit / agents / CRM-client wiring (Phase 4/5 boundary).

---

### `services/backend/app/settings.py` (NEW — config, startup-validation)

**Analog:** `services/crm/app/config.py`

**Eager Settings instantiation pattern** (lines 1-27):
```python
"""Settings via pydantic-settings — single source of config for CRM (FOUND-04).

Eager `settings = Settings()` fails loud at first import if any required env var
is missing or unparseable. The CRM_DATABASE_URL is REQUIRED; runtime_images_dir +
seed_images_dir have sensible Docker defaults.
"""
from __future__ import annotations

from pathlib import Path

from pydantic import PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # other services' env vars present in .env are fine
    )

    crm_database_url: PostgresDsn  # Required — KeyError on startup if missing
    runtime_images_dir: Path = Path("/app/runtime_images")
    seed_images_dir: Path = Path("/app/seed/images")


settings = Settings()  # type: ignore[call-arg]  # crm_database_url comes from .env at runtime
```

**Project-specific deviations for Phase 3** (D-04..D-07, D-09):
- Required field: `backend_database_url: PostgresDsn` (NOT crm_database_url).
- Add `backend_test_database_url: PostgresDsn | None = None` (used by tests; not loaded at runtime).
- Add `redis_url: RedisDsn | None = None` (pre-staged for Phase 5/6 — D-18).
- Add `environment: Literal['development', 'demo', 'production'] = 'development'`.
- Add `jwt_secret: SecretStr` and `jwt_ttl_seconds: int = 43200` (calcified default, D-09).
- Add `admin_email: EmailStr` and `admin_password: SecretStr`.
- Add `openai_api_key: SecretStr` (loaded but NOT used yet — Phase 4 owns ChatKit; gated by validator now per D-04).
- Add `log_level: str = 'INFO'` and `log_format: Literal['json','console'] = 'json'`.
- **Add `_DEV_DEFAULTS` dict** (D-07 exact-string match — module-level, NOT inside the class):
  ```python
  _DEV_DEFAULTS = {
      "jwt_secret": "dev-secret-change-me",
      "admin_password": "admin-change-me",
      "openai_api_key": "sk-REPLACE-ME",
  }
  ```
  Module docstring MUST call out the lockstep with `.env.example`.
- **Add `@model_validator(mode='after')`** that raises `ValueError` if `environment == 'production'` AND any gated secret matches its `_DEV_DEFAULTS` string (use `.get_secret_value()` to compare). `development` and `demo` skip the check entirely (D-06).
- Keep `extra="ignore"` (`.env` carries every service's vars).
- Keep eager `settings = Settings()` at module bottom (D-05).
- Pass `--mypy[call-arg]` ignore for the same reason as the CRM analog.

---

### `services/backend/app/db.py` (NEW — infra/session, request-scoped)

**Analog:** `services/crm/app/db.py`

**Verbatim port — async session dep** (lines 1-34):
```python
"""Async session dependency for FastAPI routes.

Pattern 4 (RESEARCH §Pattern 4 lines 470-501) + Pitfall #8 mitigation:
- session is yielded inside `async with` (per-request scope, never held across requests)
- rollback on any exception, commit on success
- SessionDep is the type alias every router endpoint uses
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def get_sessionmaker(request: Request) -> async_sessionmaker[AsyncSession]:
    return request.app.state.sessionmaker  # type: ignore[no-any-return]


async def get_session(
    sessionmaker: Annotated[async_sessionmaker[AsyncSession], Depends(get_sessionmaker)],
) -> AsyncIterator[AsyncSession]:
    async with sessionmaker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# Type alias for routers
SessionDep = Annotated[AsyncSession, Depends(get_session)]
```

**Project-specific deviations for Phase 3 (D-14):**
- Verbatim port — NO behavioural changes. Comment block can stay identical.
- WS session pattern (Pitfall #8 trap #3) is explicitly NOT addressed here; deferred to Phase 6 when WS handler lands.

---

### `services/backend/app/persistence/base.py` (NEW — model base, declarative)

**Analog:** `services/crm/app/models/base.py`

**Pattern** (lines 1-23):
```python
"""DeclarativeBase + single-tenant sentinel per ADR 0001.

CRITICAL (Pitfall #14): This `Base` is SEPARATE from any future backend `Base`.
NEVER imported by services/backend/. The architectural seam is verified by
tests/test_no_backend_import.py (Plan 10).
"""
from __future__ import annotations

import uuid

from sqlalchemy.orm import DeclarativeBase

# The single-tenant sentinel from ADR 0001. The same value the backend uses;
# document this in the file so any change is a coordinated edit across services.
SINGLE_TENANT_ORG_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


class Base(DeclarativeBase):
    """The CRM's own DeclarativeBase. NEVER imported by services/backend/.
    Pitfall #14 verified by tests/test_no_backend_import.py.
    """
    pass
```

**Project-specific deviations for Phase 3:**
- Mirror exactly — INVERT the comment ownership: this file is the BACKEND's `Base`, not the CRM's. Update the docstring to say "NEVER imported by services/crm/". Phase 3 also adds `services/backend/tests/test_no_crm_import.py` (mirror of CRM's test_no_backend_import.py) to enforce the seam from the backend side.
- `SINGLE_TENANT_ORG_ID` value is the SAME constant — do NOT change. Document the cross-service coordination in the same comment.

---

### `services/backend/app/persistence/models/__init__.py` (NEW — model index, re-export)

**Analog:** `services/crm/app/models/__init__.py`

**Pattern** (lines 1-11):
```python
"""Re-export every model module so alembic/env.py picks up Base.metadata.

DO NOT remove unused-import warnings here — these imports are load-bearing
for Alembic autogenerate (Plan 05). The `__all__` makes intent explicit.
"""
from __future__ import annotations

from app.models import customer, order, product, return_  # noqa: F401
from app.models.base import SINGLE_TENANT_ORG_ID, Base

__all__ = ["Base", "SINGLE_TENANT_ORG_ID", "customer", "order", "product", "return_"]
```

**Project-specific deviations for Phase 3 (D-15 mitigation #1):**
- Module path: `from app.persistence.models import (...)` and `from app.persistence.base import SINGLE_TENANT_ORG_ID, Base`.
- Re-export ALL 7 modules (D-08): `admin_user, agent_config, conversation, turn, tool_call, chatkit_thread, chatkit_item`.
- Keep `# noqa: F401` on the import block.
- Keep `__all__` explicit (load-bearing for `alembic/env.py` mitigation #1).

---

### `services/backend/app/persistence/models/admin_user.py` (NEW — model, CRUD)

**Analog:** `services/crm/app/models/customer.py`

**UUID PK + email-unique + org_id pattern** (lines 1-29):
```python
"""Customer model — explicit entity per D-02."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import SINGLE_TENANT_ORG_ID, Base


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False, default=SINGLE_TENANT_ORG_ID, index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False,
    )

    __table_args__ = (
        Index("ix_customers_org_id_id", "org_id", "id"),
    )
```

**Project-specific deviations for Phase 3 (D-08 schema for `admin_users`):**
- `__tablename__ = "admin_users"`.
- Drop `name`. Replace with: `email` (unique, indexed, the lookup key — D-02), `password_hash: Mapped[str] = mapped_column(String(255), nullable=False)` (argon2 hashes are <100 chars but 255 leaves room for future scheme migration).
- Add `last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)` — populated on login (D-09).
- Composite index name: `ix_admin_users_org_id_id`.
- Imports: swap `app.models.base` → `app.persistence.base`.

---

### `services/backend/app/persistence/models/agent_config.py` (NEW — model, CRUD)

**Analog:** `services/crm/app/models/customer.py` + `services/crm/app/models/order.py` (FK pattern)

**FK pattern from `order.py` lines 38-41:**
```python
customer_id: Mapped[uuid.UUID] = mapped_column(
    ForeignKey("customers.id"), nullable=False, index=True,
)
```

**Project-specific deviations for Phase 3 (D-08 schema for `agent_configs`):**
- Columns: `id` (UUID PK, `default=uuid.uuid4`), `key` (`String(64)`, unique, indexed — values: `'triage'|'order'|'catalog'|'returns'`), `display_name` (`String(255)`), `model` (`String(128)`), `instructions` (`Text`), `updated_at` (`DateTime(timezone=True)`, `default=lambda: datetime.now(UTC)`), `updated_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("admin_users.id"), nullable=True)`, `org_id` (the sentinel pattern).
- DO NOT add a `relationship()` to `AdminUser` — Phase 5 may add. Phase 3 ships only the column.
- Phase 3 ships table EMPTY — Phase 5 seeds the 4 default rows.
- Composite index: `ix_agent_configs_org_id_id`.
- Note in CONTEXT.md D-08 line 66: "Phase 5 seeds the 4 default rows; Phase 3 ships the table empty."

---

### `services/backend/app/persistence/models/conversation.py` (NEW — model, CRUD)

**Analog:** `services/crm/app/models/customer.py`

**Project-specific deviations for Phase 3 (D-08 schema for `conversations`):**
- Columns: `id` (UUID PK — used as ChatKit thread_id; `default=uuid.uuid4`), `user_name` (`String(255)`), `created_at` (`DateTime(timezone=True)`), `ended_at` (`DateTime(timezone=True) | None`, nullable), `last_activity_at` (`DateTime(timezone=True)`), `title` (`String(255) | None`, nullable), `org_id`.
- Composite index: `ix_conversations_org_id_id`.
- DO NOT add `relationship` to Turn — Phase 5 adds when needed.
- DO NOT add Store-write logic — Phase 4 owns `PgChatKitStore`.

---

### `services/backend/app/persistence/models/turn.py` (NEW — model, CRUD)

**Analog:** `services/crm/app/models/order.py` (FK + nullable timestamps pattern)

**Pattern from `order.py` (lines 33-55):**
```python
class Order(Base):
    __tablename__ = "orders"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False, default=SINGLE_TENANT_ORG_ID, index=True,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customers.id"), nullable=False, index=True,
    )
    customer_name: Mapped[str] = mapped_column(String(255), nullable=False)   # D-02 snapshot
    customer_email: Mapped[str] = mapped_column(String(255), nullable=False)  # D-02 snapshot
    status: Mapped[OrderStatus] = mapped_column(nullable=False, default=OrderStatus.PENDING)
    total_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    placed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
    )
    items: Mapped[list[OrderItem]] = relationship(
        back_populates="order", cascade="all, delete-orphan", lazy="selectin",
    )
```

**Project-specific deviations for Phase 3 (D-08 schema for `turns`):**
- Columns: `id` (UUID PK), `conversation_id` (FK `conversations.id`, indexed), `agent_name` (`String(64)`), `role` (`String(16)`, values: `'user'|'assistant'` — use a `String` not an enum to keep it simple; Phase 5 may convert), `content` (`Text`), `started_at` (`DateTime(timezone=True)`), `completed_at` (`DateTime(timezone=True) | None`), `duration_ms` (`Integer | None`), `input_tokens` (`Integer | None`), `output_tokens` (`Integer | None`), `total_tokens` (`Integer | None`), `reasoning_tokens` (`Integer | None`), `model` (`String(128) | None`), `org_id`.
- DO NOT add `relationship` to ToolCall — Phase 5 adds.
- Composite index: `ix_turns_org_id_id`.

---

### `services/backend/app/persistence/models/tool_call.py` (NEW — model, CRUD)

**Analog:** `services/crm/app/models/order.py` (FK pattern)

**Project-specific deviations for Phase 3 (D-08 schema for `tool_calls`):**
- Columns: `id` (UUID PK), `turn_id` (FK `turns.id`, indexed), `tool_name` (`String(64)`), `arguments_json` (`JSONB`), `result_json` (`JSONB | None`), `started_at` (`DateTime(timezone=True)`), `completed_at` (`DateTime(timezone=True)`), `duration_ms` (`Integer`), `error` (`Text | None`), `org_id`.
- JSONB import: `from sqlalchemy.dialects.postgresql import JSONB`.
- Composite index: `ix_tool_calls_org_id_id`.

---

### `services/backend/app/persistence/models/chatkit_thread.py` + `chatkit_item.py` (NEW — model, CRUD)

**Analog:** `services/crm/app/models/customer.py` (column shape) + `services/crm/app/models/order.py` (FK pattern)

**Project-specific deviations for Phase 3 (D-08 schema):**
- `chatkit_threads`: `id` (`String(255)`, PK — ChatKit thread ID = `conversations.id`), `user_id` (`String(255)`), `created_at` (`DateTime(timezone=True)`), `data` (`JSONB`), `org_id`.
- `chatkit_items`: `id` (`String(255)`, PK), `thread_id` (`String(255)`, FK `chatkit_threads.id`, indexed), `user_id` (`String(255)`), `created_at` (`DateTime(timezone=True)`), `data` (`JSONB`), `org_id`.
- **String PKs** (NOT UUID) — ChatKit thread/item IDs are externally-issued strings (ARCHITECTURE §3.5).
- Composite indexes: `ix_chatkit_threads_org_id_id` + `ix_chatkit_items_org_id_id`.
- Phase 3 ships tables EMPTY. Phase 4's `PgChatKitStore` is the only write path.

---

### `services/backend/alembic/env.py` (NEW — migration config)

**Analog:** `services/crm/alembic/env.py`

**Verbatim port — Pitfall #9 mitigated** (full file, 103 lines):
```python
"""Alembic env.py — Pitfall #9 mitigated.

Mitigations applied (in order of appearance below):
1. Explicit model imports via app.models import → target_metadata.tables non-empty
2. assert len(target_metadata.tables) > 0 — fails LOUDLY if autogenerate finds no models
3. NullPool — Alembic's connection does not collide with the test pool
4. URL escape: we set sqlalchemy.url AT RUNTIME via config.set_main_option, but BEFORE
   that we %-escape the URL string for ConfigParser interpolation safety.
"""
# ruff: noqa: I001
from __future__ import annotations

import asyncio
import os
from logging.config import fileConfig

from sqlalchemy import Connection, pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

# --- Mitigation #1: explicit model imports ---
from app.models.base import Base  # noqa: E402,F401
from app.models import (  # noqa: E402,F401
    customer,
    order,
    product,
    return_,
)

target_metadata = Base.metadata

# --- Mitigation #2: assert non-empty ---
assert len(target_metadata.tables) > 0, (
    "alembic/env.py: target_metadata.tables is empty. "
    "This means autogenerate will produce empty migrations. "
    "Check that app/models/__init__.py imports every model module."
)

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# --- Mitigation #4: URL %-escape ---
raw_url = os.environ["CRM_DATABASE_URL"]  # KeyError if missing — explicit failure
escaped_url = raw_url.replace('%', '%%')
config.set_main_option("sqlalchemy.url", escaped_url)


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    # --- Mitigation #3: NullPool ---
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

**Project-specific deviations for Phase 3 (D-15 — exact recipe mirror):**
- Swap `from app.models.base import Base` → `from app.persistence.base import Base`.
- Swap `from app.models import (customer, order, product, return_,)` → `from app.persistence.models import (admin_user, agent_config, conversation, turn, tool_call, chatkit_thread, chatkit_item,)`.
- Swap `os.environ["CRM_DATABASE_URL"]` → `os.environ["BACKEND_DATABASE_URL"]`.
- KEEP all 4 mitigations + the `# ruff: noqa: I001` directive at top.
- Keep the `# noqa: E402,F401` on the model-import block.
- After Phase 3 first migration lands, `target_metadata.tables` should equal 7 (D-16 migration smoke).

---

### `services/backend/alembic.ini` (NEW — migration config, static)

**Analog:** `services/crm/alembic.ini`

**Verbatim port — pay attention to the blank `sqlalchemy.url` line:**
- Line 81: `sqlalchemy.url =                 ; intentionally blank — env.py reads from CRM_DATABASE_URL`
- Phase 3: change comment to `; intentionally blank — env.py reads from BACKEND_DATABASE_URL`
- Keep `script_location = alembic`, `prepend_sys_path = .`, `path_separator = os`, all logging blocks.

---

### `services/backend/alembic/script.py.mako` (NEW — migration template)

**Analog:** `services/crm/alembic/script.py.mako`

**Verbatim port — no deviations.**

---

### `services/backend/alembic/versions/{rev}_initial_backend_schema.py` (NEW — migration)

**Analog:** `services/crm/alembic/versions/be889354607d_initial_crm_schema.py`

**Migration shape (lines 21-105) — generated via `alembic revision --autogenerate -m "initial backend schema"`:**

The CRM migration is the canonical template. Notice:
- One `op.create_table(...)` per model.
- Each table has `org_id`, indexes from `__table_args__`, FKs as `sa.ForeignKeyConstraint`.
- Indexes named via `op.create_index(op.f('ix_..._...'), ...)` for autogenerate-derived names + `op.create_index('ix_..._org_id_id', ..., ['org_id', 'id'])` for the composite.
- Postgres ENUMs: `sa.Enum('PENDING', 'CONFIRMED', ..., name='orderstatus')`.
- `downgrade()` reverses every `create_table` + `create_index` in reverse order.

**Project-specific deviations for Phase 3 (D-08, D-15):**
- This file is generated, NOT hand-written. Run `make migrate-backend-revision MSG="initial backend schema"` (after Phase 3 fills the Make target) to autogenerate.
- Expected output: 7 `op.create_table(...)` blocks (`admin_users`, `agent_configs`, `conversations`, `turns`, `tool_calls`, `chatkit_threads`, `chatkit_items`).
- Verify each table has the `ix_<table>_org_id_id` composite index.
- Hand-edit may be needed for: JSONB column type rendering (autogenerate sometimes emits `sa.JSON()` instead of `postgresql.JSONB()`).
- Migration smoke test: `alembic upgrade head` from empty DB succeeds; `target_metadata.tables` has length 7 (D-16).

---

### `services/backend/app/seed/__init__.py` (NEW — module init)

**Analog:** `services/crm/app/seed/__init__.py`

**Pattern** (lines 1-2):
```python
"""CRM seed module — `python -m app.seed.run` is the entrypoint invoked by `make seed-crm`."""
from __future__ import annotations
```

**Project-specific deviations for Phase 3:**
- Update docstring to: `"""Backend seed module — `python -m app.seed.run admin` is the entrypoint invoked by `make seed-admin`."""`.

---

### `services/backend/app/seed/run.py` (NEW — CLI entrypoint, batch)

**Analog:** `services/crm/app/seed/run.py`

**CLI entrypoint pattern** (lines 16-46):
```python
from __future__ import annotations

import asyncio
import json
import random
import shutil

from faker import Faker
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import settings
from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.product import Product
from app.seed.customers import generate_customers
from app.seed.orders import generate_orders
from app.seed.returns import generate_returns

SEED = 42  # locked — same seed twice produces identical data


async def main() -> None:
    print("[seed-crm] starting wipe-and-reseed (D-07)")
    fake = Faker(["uk_UA"])
    Faker.seed(SEED)
    fake.seed_instance(SEED)
    random.seed(SEED)

    engine = create_async_engine(str(settings.crm_database_url))
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)

    async with sessionmaker() as session:
        # ... TRUNCATE + add_all per model ...
        await session.commit()

    await engine.dispose()
    print("[seed-crm] complete")


if __name__ == "__main__":
    asyncio.run(main())
```

**Project-specific deviations for Phase 3 (D-01, D-02):**
- **Subcommand dispatch:** the CLI accepts an argv positional `admin` (only allowed value in Phase 3). Mirrors the spec from CONTEXT.md D-01: `docker compose exec -T backend uv run python -m app.seed.run admin`.
- Imports: swap `from app.config import settings` → `from app.settings import settings`, `from app.models.base import SINGLE_TENANT_ORG_ID` → `from app.persistence.base import SINGLE_TENANT_ORG_ID`.
- Drop Faker / triple-seed / TRUNCATE blocks — admin seed is single-row upsert, NOT wipe-and-reseed (D-02).
- Drop `customers / orders / returns` generation. Replace with: `from app.seed.admin import upsert_admin; await upsert_admin(session, settings)`.
- Engine URL: `str(settings.backend_database_url)`.
- Print prefix: `[seed-admin]` (matches CRM's `[seed-crm]` namespacing for grep-ability).
- `if __name__ == "__main__":` block parses `sys.argv[1]`, dispatches to `admin`, raises on unknown subcommand. Future-extensible for v2 (e.g., `python -m app.seed.run agent_configs`).

---

### `services/backend/app/seed/admin.py` (NEW — seed function, upsert)

**Analog:** `services/crm/app/seed/customers.py` (function shape only — payload differs)

**Function-shape pattern from `customers.py` (lines 20-48):**
```python
def generate_customers(fake: Faker, count: int) -> list[Customer]:
    """~15-20 customers with Ukrainian names, varied created_at."""
    out: list[Customer] = []
    now = datetime.now(UTC)
    for _ in range(count):
        # ...
        out.append(Customer(
            name=name,
            email=email,
            created_at=created_at,
            org_id=SINGLE_TENANT_ORG_ID,
        ))
    return out
```

**Project-specific deviations for Phase 3 (D-02 — upsert by email):**
- Function signature: `async def upsert_admin(session: AsyncSession, settings: Settings) -> AdminUser`.
- Read `settings.admin_email` and `settings.admin_password.get_secret_value()` from `.env`.
- Hash password via `app.auth.passwords.hash_password(plain)` (argon2-cffi default params).
- SELECT existing row: `await session.execute(select(AdminUser).where(AdminUser.email == settings.admin_email))`. Use `.scalar_one_or_none()` (mirrors `services/crm/app/routers/customers.py` line 22).
- If exists: UPDATE `password_hash` (re-hash on every call — D-02). DO NOT update `created_at` or `id`. Print `[seed-admin] updated existing admin: {email}`.
- If not exists: INSERT new row with `org_id=SINGLE_TENANT_ORG_ID` (default applies; mirror `services/crm/app/seed/customers.py` line 46). Print `[seed-admin] inserted new admin: {email}`.
- D-03 consequence: orphan rows are NOT cleaned up. Document in module docstring.
- `await session.commit()` at the end (or rely on caller's session.commit() — Phase 3 chooses caller-commits to mirror CRM's `session.commit()` in `seed/run.py`).

---

### `services/backend/app/auth/passwords.py` (NEW — utility, sync)

**Analog:** **NO DIRECT ANALOG** — first auth module in the project.

**Use STACK.md pin: argon2-cffi (NOT passlib).** CONTEXT.md D-09 + CLAUDE.md "argon2-cffi (avoid passlib / python-jose)".

**Recommended shape** (canonical argon2-cffi idioms):
```python
"""Password hashing via argon2-cffi.

NEVER use passlib (CLAUDE.md / STACK.md "What NOT to Use"). argon2-cffi ships
constant-time verify built-in.
"""
from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

# Single hasher instance — argon2-cffi's defaults are conservative (memory_cost
# = 65536 KiB, time_cost = 3, parallelism = 4). Tune in Phase 8 only if perf
# metrics show a hash bottleneck.
_hasher = PasswordHasher()


def hash_password(plain: str) -> str:
    """Return an argon2id hash. Salt is auto-generated by argon2-cffi."""
    return _hasher.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    """Constant-time verify. Returns False on any failure (mismatch / bad encoding)."""
    try:
        _hasher.verify(hashed, plain)
        return True
    except VerifyMismatchError:
        return False
```

**Project-specific notes:**
- Use the module-level `_hasher` (not a function-scoped one) so Phase 6 can reuse without re-instantiation cost.
- Do NOT swallow non-`VerifyMismatchError` exceptions (e.g., `InvalidHash`) — let them propagate so corrupted DB rows are visible during admin login. Tests in `tests/test_passwords.py` exercise both paths.

---

### `services/backend/app/auth/jwt.py` (NEW — utility, sync)

**Analog:** **NO DIRECT ANALOG** — first auth module in the project.

**Use STACK.md pin: PyJWT (NOT python-jose).** CONTEXT.md D-09.

**Recommended shape** (canonical PyJWT idioms, HS256):
```python
"""JWT encode/decode via PyJWT (HS256).

NEVER use python-jose (CLAUDE.md / STACK.md "What NOT to Use"). PyJWT ships
HS256 + RS256 + EdDSA support out of the box.

Phase 3 D-09: stateless 12h TTL, no refresh, no denylist. Single-worker uvicorn
(BEND-07) means no distributed revocation problem in v1; FORK_CHECKLIST §2
notes Redis denylist as a fork concern.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass

import jwt

from app.settings import settings


@dataclass(frozen=True)
class JwtPayload:
    sub: str  # admin_user.id (str UUID)
    email: str
    iat: int
    exp: int


def encode_token(admin_id: uuid.UUID, email: str) -> tuple[str, int]:
    """Returns (jwt_string, exp_unix_seconds). Caller persists last_login_at separately."""
    iat = int(time.time())
    exp = iat + settings.jwt_ttl_seconds
    payload = {"sub": str(admin_id), "email": email, "iat": iat, "exp": exp}
    token = jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm="HS256")
    return token, exp


def decode_token(token: str) -> JwtPayload:
    """Raises jwt.InvalidTokenError (or subclasses) on any failure.

    The dependency layer (auth/dependencies.py) catches and returns 401."""
    raw = jwt.decode(token, settings.jwt_secret.get_secret_value(), algorithms=["HS256"])
    return JwtPayload(sub=raw["sub"], email=raw["email"], iat=raw["iat"], exp=raw["exp"])
```

**Project-specific notes:**
- Payload shape: `{sub: str(UUID), email: str, iat: int, exp: int}` (D-09). NO `typ`, no nested claims.
- TTL from `settings.jwt_ttl_seconds` (default 43200 = 12h, calcified via `.env.example`).
- `algorithms=["HS256"]` is a list (PyJWT requirement; passing a string is a footgun the lib catches but flags as a `DeprecationWarning`).
- Tests in `tests/test_jwt.py` cover: encode/decode round-trip, expired token rejection, tampered signature rejection, `algorithms=['none']` attack rejection.

---

### `services/backend/app/auth/dependencies.py` (NEW — FastAPI dep)

**Analog:** `services/crm/app/db.py` (Annotated dep alias shape — lines 31-34)

**Pattern:**
```python
SessionDep = Annotated[AsyncSession, Depends(get_session)]
```

**Recommended shape** (D-10 — `Depends(get_current_admin)` returns the AdminUser):
```python
"""FastAPI auth dependency — get_current_admin.

D-10: applied as a router-level dep on /api/admin (everything except /auth/login).
Phase 6 mounts /conversations, /agents, /stats sub-routers under the same prefix
and inherits the 401 guard for free.
"""
from __future__ import annotations

import uuid
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select

from app.auth.jwt import decode_token
from app.db import SessionDep
from app.persistence.models.admin_user import AdminUser

_bearer = HTTPBearer(auto_error=False)


async def get_current_admin(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    session: SessionDep,
) -> AdminUser:
    if creds is None or creds.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    try:
        payload = decode_token(creds.credentials)
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    admin = (await session.execute(
        select(AdminUser).where(AdminUser.id == uuid.UUID(payload.sub)),
    )).scalar_one_or_none()
    if admin is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    return admin


# Optional shorthand for routers (matches the SessionDep alias style)
AdminDep = Annotated[AdminUser, Depends(get_current_admin)]
```

**Project-specific notes (D-10):**
- `auto_error=False` on `HTTPBearer` so we control the 401 response shape (FastAPI's default is `403`, which CONTEXT.md D-10 explicitly contradicts ("every `/api/admin/*` returns 401")).
- Catch `jwt.InvalidTokenError` (the parent class — covers expired, signature mismatch, malformed). Do NOT add custom branches per error type in v1.
- DB lookup by `id` (NOT `email`) — sub claim is the UUID. If admin was deleted post-login, this returns `None` and we return 401.
- `AdminDep` alias mirrors `SessionDep` style from `services/crm/app/db.py` line 34.

---

### `services/backend/app/api/admin/auth.py` (NEW — router, request-response)

**Analog:** `services/crm/app/routers/customers.py` (router-decl shape) + `services/crm/app/routers/products.py` (multi-endpoint shape)

**Router declaration pattern from `customers.py` (lines 1-13):**
```python
"""/api/customers router — D-02 read-only customer detail."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.db import SessionDep
from app.models.customer import Customer
from app.schemas.customers import CustomerRead

router = APIRouter(prefix="/customers", tags=["customers"])
```

**Multi-endpoint pattern from `products.py` (lines 24-70):**
```python
@router.get("", response_model=Page[ProductRead])
async def list_products(...) -> Page[ProductRead]: ...

@router.get("/{slug}", response_model=ProductRead)
async def get_product(slug: str, session: SessionDep) -> ProductRead:
    product = (await session.execute(
        select(Product).where(Product.slug == slug),
    )).scalar_one_or_none()
    if product is None:
        raise HTTPException(status_code=404, detail=f"Product '{slug}' not found")
    return ProductRead.model_validate(product)
```

**Project-specific deviations for Phase 3 (D-10):**
- Three endpoints in one file:
  - `POST /login` — body `{email, password}` → `200 {access_token, expires_at}` or `401`.
  - `POST /logout` — `204 No Content` (stateless; client discards token — D-09).
  - `GET /me` — returns `AdminUser` (id, email, created_at, last_login_at; **never** password_hash). Requires `Depends(get_current_admin)`.
- Router prefix: `APIRouter(prefix="/auth", tags=["admin-auth"])`.
- The PARENT `/api/admin` router (declared in `app/main.py`) attaches `Depends(get_current_admin)` as a router-level dep. The `/login` endpoint MUST be exempt — declared on a separate inner router OR via an explicit `dependencies=[]` override (see `fastapi.APIRouter` docs; D-10 says router-level dep on `/api/admin`, exemptions for `/login`).
- Schemas: `LoginRequest(BaseModel)` with `email: EmailStr, password: str`; `LoginResponse(BaseModel)` with `access_token: str, expires_at: int`; `AdminMeResponse(BaseModel)` with `id: uuid.UUID, email: EmailStr, created_at: datetime, last_login_at: datetime | None`. Use `model_config = ConfigDict(from_attributes=True, extra="forbid")` (mirrors `services/crm/app/schemas/customers.py` line 11).
- Login implementation:
  1. Lookup admin by email (`select(AdminUser).where(AdminUser.email == body.email)` — same shape as `customers.py` line 22).
  2. If not found OR `verify_password(body.password, admin.password_hash) is False` → `HTTPException(401)`. **Do NOT leak which check failed** (timing channel; argon2-cffi verify is constant-time within itself, and a fixed-message 401 covers the rest).
  3. On success: update `admin.last_login_at = datetime.now(UTC)`, encode JWT, return `LoginResponse`.
- Tests in `tests/test_auth_login.py` cover the bad-creds 401, the success path, and the response shape.

---

### `services/backend/app/api/deps.py` (NEW — shared deps)

**Analog:** `services/crm/app/db.py` (Annotated dep alias shape — line 34)

**Project-specific notes:**
- Phase 3 keeps this file MINIMAL. Re-export `SessionDep` and `AdminDep` for convenience so future routers can do `from app.api.deps import SessionDep, AdminDep`. The actual definitions stay in `app/db.py` and `app/auth/dependencies.py` to avoid circular imports.
- Phase 6 will likely add `BusDep` (in-process pubsub) and similar — kept minimal in v1.

---

### `services/backend/app/api/admin/__init__.py` + `services/backend/app/api/__init__.py` (NEW — re-exports)

**Analog:** `services/crm/app/routers/__init__.py`

**Pattern** (lines 1-9):
```python
"""Re-exports of FastAPI routers for app/main.py."""
from __future__ import annotations

from app.routers import customers, health, orders, products, returns

__all__ = ["customers", "health", "orders", "products", "returns"]
```

**Project-specific deviations for Phase 3:**
- `app/api/admin/__init__.py`: re-export `auth`. Update __all__ accordingly.
- `app/api/__init__.py`: re-export `admin` package. Update __all__ accordingly.

---

### `services/backend/app/obs/__init__.py` (NEW — module init)

**Analog:** `services/crm/app/seed/__init__.py`

**Pattern** (line 1):
```python
"""CRM seed module — `python -m app.seed.run` is the entrypoint invoked by `make seed-crm`."""
from __future__ import annotations
```

**Project-specific deviations for Phase 3:**
- Update docstring: `"""Backend observability — structlog logging + prometheus collectors. ARCHITECTURE §7.1, §7.2."""`.

---

### `services/backend/app/obs/logging.py` (NEW — observability, structlog)

**Analog:** **NO DIRECT ANALOG** — first observability module.

**Use STACK.md pin: structlog (JSON) + 3 contextvar slots.** CONTEXT.md D-11.

**Recommended shape** (per ARCHITECTURE §7.1 + D-11):
```python
"""Structlog config + 3 contextvar slots (request_id, conversation_id, turn_id).

D-11: Phase 3 sets request_id on every HTTP request via ASGI middleware.
Phase 4 sets conversation_id in the ChatKit handler. Phase 5 sets turn_id in
PersistRunHooks.on_agent_start. Pre-staging here means Phase 4/5 just bind
the contextvar — no retrofit.
"""
from __future__ import annotations

import logging
import uuid
from contextvars import ContextVar

import structlog

from app.settings import Settings

# Pre-staged correlation slots — Phase 4/5 just .set() these.
request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
conversation_id_var: ContextVar[str | None] = ContextVar("conversation_id", default=None)
turn_id_var: ContextVar[str | None] = ContextVar("turn_id", default=None)


def _add_correlation_ids(_logger, _method_name, event_dict):
    """structlog processor: copy the contextvars onto every log line, omit None."""
    if (rid := request_id_var.get()) is not None:
        event_dict["request_id"] = rid
    if (cid := conversation_id_var.get()) is not None:
        event_dict["conversation_id"] = cid
    if (tid := turn_id_var.get()) is not None:
        event_dict["turn_id"] = tid
    return event_dict


def configure_structlog(settings: Settings) -> None:
    """Called from app/main.py lifespan startup (BEFORE engine init)."""
    renderer = (
        structlog.processors.JSONRenderer()
        if settings.log_format == "json"
        else structlog.dev.ConsoleRenderer()
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            _add_correlation_ids,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            logging.getLevelNamesMapping()[settings.log_level],
        ),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
```

**ASGI middleware in `app/main.py` (D-11)** sets `request_id_var` to a fresh UUIDv7 (or v4 — uuid7 isn't in stdlib until 3.14, so use `uuid.uuid4().hex` in 3.13) before each request and resets on `finally`.

**Project-specific notes:**
- Pre-staging the 3 slots NOW (even though only `request_id` fires in Phase 3) is the whole point of D-11 — Phase 4/5 land with no retrofit.
- `settings.log_format == "json"` is the default; `"console"` switches to colored renderer for dev iteration.

---

### `services/backend/app/obs/metrics.py` (NEW — observability, prometheus)

**Analog:** **NO DIRECT ANALOG** — first metrics module.

**Use STACK.md pin: prometheus_client + prometheus-fastapi-instrumentator.** CONTEXT.md D-12.

**Recommended shape** (per ARCHITECTURE §7.2 + D-12 — register with zero values; Pitfall #18):
```python
"""Prometheus collectors — registered at lifespan startup with zero values.

D-12 (Pitfall #18): every collector is registered NOW so Grafana panels
provisioned in Phase 8 never show 'no data'. Phase 5 RunHooks adds the real
observations; the collector definitions stay here.
"""
from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

# Per ARCHITECTURE §7.2 buckets
TURN_BUCKETS = (0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 60.0)
TOOL_BUCKETS = (0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0)

# Live in Phase 3 (DB pool gauge populated from engine pool stats by a 1Hz tick)
db_pool_in_use = Gauge(
    "db_pool_in_use",
    "Current number of in-use connections in the SQLAlchemy async pool.",
)

# Phase 5 RunHooks observes — Phase 3 ships zero observations (Pitfall #18)
ai_turn_duration_seconds = Histogram(
    "ai_turn_duration_seconds",
    "AI turn (prompt → final) duration in seconds.",
    labelnames=["agent"],
    buckets=TURN_BUCKETS,
)
ai_tool_call_duration_seconds = Histogram(
    "ai_tool_call_duration_seconds",
    "Tool-call duration in seconds.",
    labelnames=["tool", "status"],
    buckets=TOOL_BUCKETS,
)
conversations_total = Counter(
    "conversations_total",
    "Total conversations created (Counter).",
)
turns_total = Counter(
    "turns_total",
    "Total AI turns processed.",
    labelnames=["agent"],
)
tool_calls_total = Counter(
    "tool_calls_total",
    "Total tool calls processed.",
    labelnames=["tool", "status"],
)


def register(app) -> None:
    """Mount /metrics + start the DB pool gauge tick. Called from main.py lifespan."""
    from prometheus_fastapi_instrumentator import Instrumentator
    Instrumentator().instrument(app).expose(app, endpoint="/metrics")
    # The DB pool tick is launched as a lifespan task — see main.py.
```

**Project-specific notes (D-12, Pitfall #18):**
- All histograms use the buckets from ARCHITECTURE §7.2 — DO NOT change without coordinating Phase 8 Grafana provisioning.
- `db_pool_in_use` is the only collector that fires in Phase 3 — fed by a tiny `asyncio.create_task` polling `app.state.engine.pool.checkedout()` every 5s. Phase 3 mounts the task in `main.py` lifespan and cancels it on shutdown.
- The other collectors are REGISTERED but never observed in Phase 3 — that is the entire Pitfall #18 mitigation.
- mypy override block in `pyproject.toml` adds `prometheus_fastapi_instrumentator.*` (the lib lacks bundled stubs as of 2026-05).

---

### `services/backend/tests/conftest.py` (FILL placeholder — test fixtures)

**Analog:** `services/crm/tests/conftest.py`

**Verbatim port — strategy + 3 fixtures** (full file, 119 lines):

Critical pieces to mirror:
- Lines 23-41: imports + `from app.main import app`.
- Lines 54-74: `engine` fixture — session-scoped + `loop_scope="session"` + NullPool + `Base.metadata.create_all` setup, drop_all teardown, REFUSE if `_test` not in URL.
- Lines 77-90: `_truncate_all` helper.
- Lines 93-99: `session` fixture — per-test TRUNCATE.
- Lines 102-118: `client` fixture — per-test TRUNCATE + ASGITransport.

**Project-specific deviations for Phase 3 (D-16):**
- Swap `os.environ.get("CRM_TEST_DATABASE_URL")` → `os.environ.get("BACKEND_TEST_DATABASE_URL")`.
- Swap `from app.models import customer, order, product, return_  # noqa: F401` → `from app.persistence.models import (admin_user, agent_config, conversation, turn, tool_call, chatkit_thread, chatkit_item)  # noqa: F401`.
- Swap `from app.models.base import Base` → `from app.persistence.base import Base`.
- TRUNCATE table list (lines 87-89) — replace with the backend's 7 tables, child-before-parent FK order:
  ```sql
  TRUNCATE TABLE chatkit_items, chatkit_threads, tool_calls, turns,
                 conversations, agent_configs, admin_users
  RESTART IDENTITY CASCADE
  ```
  (Order: chatkit_items → chatkit_threads (FK), tool_calls → turns (FK), turns → conversations (FK), agent_configs → admin_users (FK on `updated_by_admin_id`).)
- Keep the schema-creation trade-off comment (lines 18-19, 64-68) — backend tests use `Base.metadata.create_all`, NOT `alembic upgrade head`. Migration correctness verified by `tests/test_migration.py` (D-16 migration smoke).
- Keep `pytest_asyncio.fixture(loop_scope="session")` on every async fixture (Additive Pitfall I).

---

### `services/backend/tests/test_health.py` (KEEP, EXTEND for `/ready` real probe)

**Analog:** `services/crm/tests/test_health.py`

**Project-specific deviations for Phase 3 (D-19):**
- Keep the existing `test_health_returns_ok` — `/health` MUST stay as a no-DB liveness probe.
- Add `test_ready_succeeds_when_postgres_reachable` (uses the `client` fixture from conftest — engine wired to test DB).
- Add `test_ready_returns_503_when_pool_disposed` (close the engine pool, hit `/ready`, expect 503 + `{"ok": False}`). Mirrors `services/crm/app/routers/health.py` lines 24-36 contract.

---

### `services/backend/tests/test_auth_login.py` + `test_auth_me.py` (NEW — endpoint tests)

**Analog:** `services/crm/tests/test_customers.py`

**Pattern** (full file, 28 lines):
```python
"""Endpoint smoke for /api/customers (D-02 read-only)."""
from __future__ import annotations

import pytest

from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.customer import Customer


@pytest.mark.asyncio
async def test_get_customer_404(client):
    r = await client.get("/api/customers/00000000-0000-0000-0000-000000000999")
    assert r.status_code == 404
    assert "not found" in r.json()["detail"].lower()


@pytest.mark.asyncio
async def test_get_customer_happy_path(client, session):
    cust = Customer(name="Олена", email="olena@example.com", org_id=SINGLE_TENANT_ORG_ID)
    session.add(cust)
    await session.commit()

    r = await client.get(f"/api/customers/{cust.id}")
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "Олена"
    assert body["email"] == "olena@example.com"
```

**Project-specific deviations for Phase 3 (D-16):**
- `test_auth_login.py`: cover `bad creds → 401`, `success → 200 with access_token` (decode and verify `sub`/`email` round-trip), `last_login_at` updated post-success.
- `test_auth_me.py`: cover `no token → 401`, `bad token → 401`, `expired token → 401`, `valid token → 200 with admin shape (no password_hash leak)`.
- Use the `client` + `session` fixtures from conftest. Insert an admin via `session.add()` + `session.commit()` (mirrors `test_customers.py` lines 18-22) before exercising endpoints.
- For the `me` test that hits `/api/admin/auth/me`, build the Authorization header: `client.get("/api/admin/auth/me", headers={"Authorization": f"Bearer {token}"})`.

---

### `services/backend/tests/test_settings.py` (NEW — prod-secret guard unit test)

**Analog:** Unit-test shape from `services/crm/tests/test_seed.py` (lines 44-62 — pytest async, multiple cases, assert on outputs).

**Project-specific deviations for Phase 3 (D-04..D-07, D-16):**
- Pure unit test — `monkeypatch.setenv(...)` to construct a `Settings()` per case. NO database access.
- Cases:
  - `environment='production'` + dev `JWT_SECRET` → `ValueError` raised by `model_validator`.
  - `environment='production'` + dev `ADMIN_PASSWORD` → `ValueError`.
  - `environment='production'` + dev `OPENAI_API_KEY` → `ValueError`.
  - `environment='production'` + ALL secrets rotated → no error.
  - `environment='development'` + dev secrets → no error (gate skipped — D-06).
  - `environment='demo'` + dev secrets → no error (gate skipped — D-06).
  - Substring match (`"change-me"` rather than exact `"dev-secret-change-me"`) → no error (exact-string rule from D-07).

---

### `services/backend/tests/test_passwords.py` + `test_jwt.py` (NEW — unit tests)

**Analog:** **NO DIRECT ANALOG** — pure unit tests of new utilities.

**Project-specific notes (D-16):**
- `test_passwords.py`: hash a password → verify success returns True; hash + verify with wrong plain → False (NOT raised); same plain hashed twice produces different hashes (random salt).
- `test_jwt.py`: encode → decode round-trip preserves `sub` + `email`; decode an expired token raises `jwt.ExpiredSignatureError`; decode with wrong secret raises `jwt.InvalidSignatureError`; decode with `algorithms=['none']` attack rejected.

---

### `services/backend/tests/test_seed_admin.py` (NEW — idempotency)

**Analog:** `services/crm/tests/test_seed.py` (test shape — invoke twice, compare outputs)

**Pattern from `test_seed.py` lines 44-62 — invoke-twice, compare-results:**
```python
@pytest.mark.asyncio
async def test_customer_generator_is_deterministic():
    fake = _reset_seeds()
    customers_1 = generate_customers(fake, count=10)
    fake = _reset_seeds()
    customers_2 = generate_customers(fake, count=10)
    names_1 = [c.name for c in customers_1]
    names_2 = [c.name for c in customers_2]
    # ...
    assert names_1 == names_2, ...
```

**Project-specific deviations for Phase 3 (D-02 idempotency):**
- Uses `session` fixture (real Postgres test DB). Mirror the test_seed.py "invoke twice" pattern, but for **upsert**:
  - First call: `await upsert_admin(session, settings)`, `await session.commit()` → assert exactly 1 row in `admin_users` matching `settings.admin_email`. Capture `admin.id` and `admin.password_hash`.
  - Second call (with same `.env` settings): `await upsert_admin(session, settings)` → assert exactly 1 row still. Capture the new `password_hash`. Assert: `id` is unchanged (UPDATE, not INSERT); `password_hash` is DIFFERENT (re-hashed; argon2 has a random salt — D-02).
  - Third call with `monkeypatch` of `settings.admin_email` to a new value → assert TWO rows now exist (orphan documented per D-03).

---

### `services/backend/tests/test_no_crm_import.py` (NEW — Pitfall #14 mirror)

**Analog:** `services/crm/tests/test_no_backend_import.py`

**Verbatim mirror — swap "backend" ↔ "crm" everywhere:**
```python
"""Pitfall #14 architectural seam: services/backend/ MUST NOT import services/crm/.
[...]
def _find_backend_src() -> Path | None:
    """Locate services/backend/ by walking up from this test file."""
    here = Path(__file__).resolve()
    for parent in [here, *here.parents][:7]:
        candidate = parent / "services" / "backend"
        if candidate.is_dir():
            return candidate
    return None


def test_backend_does_not_import_crm_models():
    backend_src = _find_backend_src()
    if backend_src is None:
        pytest.skip("services/backend/ not visible (running inside the CRM container)")

    forbidden_patterns = [
        re.compile(r"^\s*from\s+services\.crm\b", re.M),
        re.compile(r"^\s*import\s+services\.crm\b", re.M),
        re.compile(r"from\s+\.\.\s*crm", re.M),
    ]
    # ... walk + scan + assert no violations ...
```

**Project-specific deviations for Phase 3:**
- Swap `_find_backend_src` → `_find_crm_src` (look for `services/crm/`).
- Swap `test_backend_does_not_import_crm_models` → `test_crm_models_not_imported` (defensive — and similarly walks `services/backend/` for `from services.crm` patterns).
- WAIT — re-read CRM's test: it walks `services/backend/` and checks NO file imports CRM. The mirror in the BACKEND test directory should walk `services/backend/` AGAIN and check NO file imports CRM. (Same direction. The point is that BOTH test suites enforce the seam, so deleting `services/crm/` per FORK_CHECKLIST still keeps the test green in `services/backend/`.)
- Keep the WR-09 strip-comments-before-scan logic (lines 70-71).
- Keep the "skip when not visible" fallback (line 50).

---

### `services/backend/Dockerfile` (HEALTHCHECK edit only)

**Analog:** `services/crm/Dockerfile` line 70-72 (already shows the correct shape — verbatim) AND the existing backend Dockerfile already has the HEALTHCHECK at line 42-44.

**Existing backend Dockerfile lines 42-44:**
```Dockerfile
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request, sys; sys.exit(0) if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status == 200 else sys.exit(1)" \
        || exit 1
```

**Project-specific deviations for Phase 3 (D-19):**
- Single-character edit: `'http://127.0.0.1:8000/health'` → `'http://127.0.0.1:8000/ready'`.
- Phase 3 main.py wires `/ready` to do a real `SELECT 1` against the pool.
- This INTENTIONALLY differs from the CRM Dockerfile (which keeps `/health` per CRM line-6 comment about cascading restart loops) because BEND-01 calcified the backend HEALTHCHECK switch to `/ready` as part of the Phase 1 plan.

---

### `services/backend/pyproject.toml` (deps additions)

**Analog:** `services/crm/pyproject.toml` (lines 6-21 — runtime deps; lines 23-37 — dev deps)

**Pattern from `crm/pyproject.toml` lines 6-21 (note structure):**
```toml
dependencies = [
  "fastapi>=0.136,<0.137",
  "uvicorn[standard]>=0.46,<0.47",
  # Phase 2 (CRM-01 .. CRM-08) — DB layer, migrations, env config, parser.
  "sqlalchemy[asyncio]>=2.0.49,<2.1",
  "asyncpg>=0.31,<0.32",
  "alembic>=1.18,<2",
  "pydantic-settings>=2.5",
  ...
]
```

**Project-specific additions for Phase 3 (D-17 — locked by STACK.md pins):**
```toml
# Phase 3 (BEND-* / AUTH-*) — DB, auth, observability.
"sqlalchemy[asyncio]>=2.0.49,<2.1",
"asyncpg>=0.31,<0.32",
"alembic>=1.18,<2",
"pydantic-settings>=2.10",
"argon2-cffi>=23",          # NOT passlib (CLAUDE.md / STACK.md "What NOT to Use")
"pyjwt>=2.10",              # NOT python-jose
"structlog>=25",
"prometheus-client>=0.21",
"prometheus-fastapi-instrumentator>=7",
"email-validator>=2.0,<3",  # required by pydantic.EmailStr in admin schemas
```

**mypy override block (currently empty in Phase 1):**
```toml
[[tool.mypy.overrides]]
module = ["asyncpg.*", "alembic.*", "prometheus_fastapi_instrumentator.*"]
ignore_missing_imports = true
```

**Pitfall F lockstep:** Ruff version (`0.15.12`) MUST stay in sync with `.pre-commit-config.yaml` line 36. No change here in Phase 3 — the CRM precedent is already pinned exact.

---

### `Makefile` (fill placeholders + add `migrate-backend-revision`)

**Analog:** `Makefile` lines 137-148 (existing CRM targets — `migrate-crm`, `migrate-crm-revision`, `seed-crm`)

**Existing CRM target shape (lines 137-141):**
```makefile
migrate-crm: ## Run Alembic migrations in the crm container (Phase 2)
	docker compose exec -T crm uv run alembic upgrade head

migrate-crm-revision: ## Generate a new Alembic revision in the crm container; usage: make migrate-crm-revision MSG="..."
	@test -n "$(MSG)" || (echo "Usage: make migrate-crm-revision MSG=\"description\"" && exit 1)
	docker compose exec -T crm uv run alembic revision --autogenerate -m "$(MSG)"
```

**Existing CRM seed target shape (lines 145-148):**
```makefile
seed-crm: migrate-crm ## Wipe-and-reseed the CRM database from seed/products.json + faker
	@docker compose ps -q crm 2>/dev/null | grep -q . || \
	 (echo "ERROR: crm container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T crm uv run python -m app.seed.run
```

**Project-specific deviations for Phase 3 (D-01, D-15, D-16):**
- Replace placeholder `migrate-backend` (line 134) with the real recipe:
  ```makefile
  migrate-backend: ## Run Alembic migrations in the backend container (Phase 3)
  	docker compose exec -T backend uv run alembic upgrade head
  ```
- Add `migrate-backend-revision` (NEW target — placed adjacent to `migrate-crm-revision`):
  ```makefile
  migrate-backend-revision: ## Generate a new Alembic revision in the backend container; usage: make migrate-backend-revision MSG="..."
  	@test -n "$(MSG)" || (echo "Usage: make migrate-backend-revision MSG=\"description\"" && exit 1)
  	docker compose exec -T backend uv run alembic revision --autogenerate -m "$(MSG)"
  ```
- Add `migrate-backend-revision` to the `.PHONY` line (line 129).
- Replace placeholder `seed-admin` (line 177) with the real recipe (mirror of `seed-crm` shape, but no `migrate-backend` prereq because seeding only needs the admin_users table — keep the prereq for consistency though):
  ```makefile
  seed-admin: migrate-backend ## Seed/upsert the bootstrap admin user from .env (D-02 idempotent)
  	@docker compose ps -q backend 2>/dev/null | grep -q . || \
  	 (echo "ERROR: backend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
  	docker compose exec -T backend uv run python -m app.seed.run admin
  ```
- Existing `migrate: migrate-backend migrate-crm` chain (line 131) just works once the placeholder is filled.
- Existing `seed: seed-crm seed-admin` chain (line 143) just works once the placeholder is filled.
- All targets follow Phase 1 D-07 hyphenated `<action>-<service>` naming and Phase 1 D-08 container-as-canonical execution.

---

### `infra/postgres/init.sql` (add 2 CREATE DATABASE lines)

**Analog:** `infra/postgres/init.sql` (existing — lines 38-44 show the CRM `\gexec` idiom).

**Existing pattern:**
```sql
\set role `echo "$POSTGRES_USER"`

SELECT format('CREATE DATABASE agentkit_crm OWNER %I', :'role')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'agentkit_crm')\gexec

SELECT format('CREATE DATABASE agentkit_crm_test OWNER %I', :'role')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'agentkit_crm_test')\gexec
```

**Project-specific deviations for Phase 3 (D-18):**
- The existing comment (lines 12-13) says "(No CREATE DATABASE for `agentkit` — the postgres image entrypoint already creates it from the POSTGRES_DB env var.)". Phase 3 KEEPS that — `agentkit` IS the entrypoint-created DB.
- Add ONE new `\gexec` line for the test DB only:
  ```sql
  -- agentkit_test — for the Phase 3 backend integration test suite (D-15/D-16).
  SELECT format('CREATE DATABASE agentkit_test OWNER %I', :'role')
  WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'agentkit_test')\gexec
  ```
- Update the file-top comment (line 3) from "Phase 2 (D-14): create both `agentkit` (Phase 3 backend) and `agentkit_crm` (Phase 2 CRM) databases on first Postgres initialisation." to extend with: "Phase 3 (D-18): also creates `agentkit_test` for the backend integration test suite."
- WAIT — the user spec says "extra `CREATE DATABASE` lines: `agentkit` (production backend DB) and `agentkit_test`". Re-reading lines 12-13 of the file: the entrypoint already creates `agentkit` from `POSTGRES_DB=agentkit`. So Phase 3 only needs to ADD `agentkit_test` (the test DB) and ALSO confirm the existing comment about `agentkit` still holds. CONTEXT.md D-18 says "two extra `CREATE DATABASE` lines: `agentkit` (production backend DB) and `agentkit_test`" — the planner should reconcile by keeping the comment that `agentkit` is entrypoint-provided AND just adding `agentkit_test`. (If the user genuinely wants a redundant `\gexec` for `agentkit`, the same idempotent shape applies — but it'll be a no-op on first init since the entrypoint already created it.)

---

### `.env.example` (activate vars)

**Analog:** `.env.example` lines 21-23 (existing CRM_DATABASE_URL + CRM_TEST_DATABASE_URL pattern).

**Existing CRM pattern (lines 20-23):**
```bash
# Phase 2 (CRM-01) — active. Reads via pydantic-settings into Settings.crm_database_url.
CRM_DATABASE_URL=postgresql+asyncpg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@${POSTGRES_HOST}:${POSTGRES_PORT}/${POSTGRES_DB}_crm
# Phase 2 (D-15) — separate DB for integration tests. Created by infra/postgres/init.sql alongside agentkit_crm.
CRM_TEST_DATABASE_URL=postgresql+asyncpg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@${POSTGRES_HOST}:${POSTGRES_PORT}/${POSTGRES_DB}_crm_test
```

**Project-specific deviations for Phase 3 (D-18):**
- Line 18-19 (currently commented backend URL):
  - Drop the `#` from line 19 — activate `BACKEND_DATABASE_URL`.
  - Update line 18 comment: from `# Phase 3 (backend) keeps the BACKEND_* line commented until BEND-02 lands.` → `# Phase 3 (BEND-02) — active. Reads via pydantic-settings into Settings.backend_database_url.`
  - Note: `${POSTGRES_DB}` evaluates to `agentkit` (line 14), so `BACKEND_DATABASE_URL=postgresql+asyncpg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@${POSTGRES_HOST}:${POSTGRES_PORT}/${POSTGRES_DB}` resolves to the `agentkit` DB — no `_backend` suffix needed (CRM uses `_crm` because it's a different DB; backend uses the default `agentkit` DB).
- Add line (right after `BACKEND_DATABASE_URL`):
  ```bash
  # Phase 3 (D-15/D-16) — separate DB for integration tests. Created by infra/postgres/init.sql alongside agentkit.
  BACKEND_TEST_DATABASE_URL=postgresql+asyncpg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@${POSTGRES_HOST}:${POSTGRES_PORT}/${POSTGRES_DB}_test
  ```
- Line 31 — drop the `#` to activate `REDIS_URL`. Update line 26-28 comment: from "Phase 1 starts the container; no service connects yet." → "Phase 3 wires `Settings.redis_url` (pre-staged); Phase 5+ uses it.".
- DO NOT change `JWT_SECRET=dev-secret-change-me` (line 39), `ADMIN_PASSWORD=admin-change-me` (line 42), or `OPENAI_API_KEY=sk-REPLACE-ME` (line 49) — these MUST stay as the dev placeholders that match `_DEV_DEFAULTS` exactly (D-07 lockstep).
- DO NOT change line 50 `CHATKIT_DOMAIN_KEY=domain_pk_local_dev` — Phase 4 will gate it (D-04 explicit deferral).

---

## Shared Patterns

### Pattern 1: org_id on every persistence model (ADR 0001)
**Source:** `services/crm/app/models/customer.py` lines 17-19 + 27 (composite index)
**Apply to:** ALL 7 backend models (admin_user, agent_config, conversation, turn, tool_call, chatkit_thread, chatkit_item)
```python
org_id: Mapped[uuid.UUID] = mapped_column(
    nullable=False, default=SINGLE_TENANT_ORG_ID, index=True,
)
# ...
__table_args__ = (
    Index("ix_<table>_org_id_id", "org_id", "id"),
)
```

### Pattern 2: from app.persistence.base import SINGLE_TENANT_ORG_ID, Base
**Source:** `services/crm/app/models/customer.py` line 10
**Apply to:** ALL 7 backend models — single-line import block at module top.

### Pattern 3: Async session with commit-on-success / rollback-on-exception
**Source:** `services/crm/app/db.py` lines 21-30
**Apply to:** Every router/service that needs DB access. Use `SessionDep` type alias — no router writes raw `async with sessionmaker()`.

### Pattern 4: HTTPException(404, f"<entity> {id} not found") on missing
**Source:** `services/crm/app/routers/customers.py` lines 22-26
**Apply to:** Admin auth login lookup (returns 401 instead, but same `scalar_one_or_none()` shape) + future `/api/admin/conversations/{id}` (Phase 6).

### Pattern 5: Pydantic v2 schema with `model_config = ConfigDict(from_attributes=True, extra="forbid")`
**Source:** `services/crm/app/schemas/customers.py` line 11
**Apply to:** `LoginRequest`, `LoginResponse`, `AdminMeResponse`. Always set both `from_attributes` AND `extra="forbid"`.

### Pattern 6: Eager `settings = Settings()` at module bottom
**Source:** `services/crm/app/config.py` line 27
**Apply to:** `services/backend/app/settings.py`. Same `# type: ignore[call-arg]` comment (mypy can't see the env vars at module-import time).

### Pattern 7: Lifespan with engine + sessionmaker bound to app.state
**Source:** `services/crm/app/main.py` lines 29-49
**Apply to:** `services/backend/app/main.py`. Add structlog config + Prometheus collector registration + DB pool gauge tick task to the startup half. Add `try/except Exception: logger.warning(...)` around `engine.dispose()` (WR-08 mitigation).

### Pattern 8: Alembic env.py with 4 mitigations (Pitfall #9)
**Source:** `services/crm/alembic/env.py` (full file)
**Apply to:** `services/backend/alembic/env.py`. Verbatim port — only swap the model-import block (`from app.persistence.models import (...)`) and the env var (`BACKEND_DATABASE_URL`).

### Pattern 9: pytest fixtures — engine (session-scope, NullPool, _test guard) + session (per-test TRUNCATE) + client (ASGITransport)
**Source:** `services/crm/tests/conftest.py` lines 54-118
**Apply to:** `services/backend/tests/conftest.py`. Verbatim port; only the import block and the TRUNCATE table list change. KEEP `loop_scope="session"` (Plan 10 deviation Rule 1) and the `_test` URL guard (T-2-10-01).

### Pattern 10: Make target with container-presence guard
**Source:** `Makefile` lines 145-148 (`seed-crm`)
**Apply to:** `seed-admin`. The `docker compose ps -q ... | grep -q .` precondition gives the developer a clear error when no container is running.

### Pattern 11: Pre-stage observability collectors with zero values (Pitfall #18)
**Source:** No analog — implement per ARCHITECTURE §7.2 + D-12.
**Apply to:** `services/backend/app/obs/metrics.py`. Phase 3 registers all collectors; only `db_pool_in_use` fires. Phase 5 RunHooks + Phase 4 ChatKit observe the others.

### Pattern 12: Pitfall #14 architectural seam (cross-service import ban)
**Source:** `services/crm/tests/test_no_backend_import.py` (full file)
**Apply to:** `services/backend/tests/test_no_crm_import.py`. Mirror — both test suites enforce the seam from their side.

---

## No Analog Found

Files where Phase 3 is the first introduction in this codebase:

| File | Role | Data Flow | Reason | Source of Pattern |
|------|------|-----------|--------|-------------------|
| `services/backend/app/auth/passwords.py` | utility | sync | First use of argon2-cffi | STACK.md "What NOT to Use" + argon2-cffi docs |
| `services/backend/app/auth/jwt.py` | utility | sync | First use of PyJWT | STACK.md + PyJWT docs |
| `services/backend/app/auth/dependencies.py` | FastAPI dep | request-response | First admin guard | ARCHITECTURE §3.8 + FastAPI docs |
| `services/backend/app/obs/logging.py` | observability | event-driven | First structlog config | ARCHITECTURE §7.1 + D-11 |
| `services/backend/app/obs/metrics.py` | observability | event-driven | First Prometheus collectors | ARCHITECTURE §7.2 + D-12 |
| `services/backend/tests/test_passwords.py` | test | unit | Tests for new utility | STACK + argon2-cffi |
| `services/backend/tests/test_jwt.py` | test | unit | Tests for new utility | STACK + PyJWT |
| `services/backend/tests/test_settings.py` | test | unit | First settings-validator unit test | mirror unit-test shape from `services/crm/tests/test_seed.py` |

For these, the planner consults:
- STACK.md (locked library pins)
- ARCHITECTURE.md (canonical shapes for Settings, JWT, structlog, Prometheus)
- CLAUDE.md (avoid-list: passlib, python-jose)
- PITFALLS.md (#13 admin lock-in, #18 cold-start, #21 .env hygiene)

---

## Metadata

**Analog search scope:**
- `services/crm/app/` (full tree — config, db, main, models, routers, schemas, seed)
- `services/crm/alembic/` (env.py, alembic.ini, script.py.mako, versions)
- `services/crm/tests/` (conftest, test_health, test_customers, test_seed, test_no_backend_import)
- `services/backend/app/main.py` (Phase 1 stub — what gets replaced)
- `services/backend/Dockerfile` + `pyproject.toml` (existing — what gets edited)
- Top-level: `Makefile`, `.env.example`, `infra/postgres/init.sql`, `docker-compose.yml`, `docker-compose.override.yml`, `.pre-commit-config.yaml`

**Files scanned:** 32 files
**Re-reads avoided:** All analog files read once with full extraction.
**Pattern extraction date:** 2026-05-03
