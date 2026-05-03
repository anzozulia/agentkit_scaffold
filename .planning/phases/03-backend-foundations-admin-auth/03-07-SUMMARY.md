---
phase: 03-backend-foundations-admin-auth
plan: 07
subsystem: observability
tags: [structlog, prometheus, prometheus-fastapi-instrumentator, contextvars, asgi-middleware, json-logging, metrics, pitfall-18]

# Dependency graph
requires:
  - phase: 03-backend-foundations-admin-auth-plan-02
    provides: "services/backend/app/settings.py with log_level + log_format Literal['json','console']"
provides:
  - "services/backend/app/obs/__init__.py — namespace marker for backend observability surface"
  - "services/backend/app/obs/logging.py — configure_structlog(settings) + 3 ContextVars (request_id, conversation_id, turn_id) + ASGI middleware factory"
  - "services/backend/app/obs/metrics.py — 6 Prometheus collectors (db_pool_in_use, ai_turn_duration_seconds, ai_tool_call_duration_seconds, conversations_total, turns_total, tool_calls_total) + register(app) helper that mounts /metrics via prometheus-fastapi-instrumentator"
  - "TURN_BUCKETS / TOOL_BUCKETS constants per ARCHITECTURE 7.2"
affects:
  - "phase-03-plan-08 (main.py): imports configure_structlog + register at lifespan startup; wires correlation_id_middleware via app.middleware('http')(...)"
  - "phase-04 (ChatKit handler): sets conversation_id_var.set(thread_id) — no logging-config retrofit needed"
  - "phase-05 (PersistRunHooks): sets turn_id_var.set(turn_id) on on_agent_start; observes ai_turn_duration_seconds, ai_tool_call_duration_seconds, conversations_total, turns_total, tool_calls_total"
  - "phase-08 (Grafana provisioning): all 6 collectors already exist with zero values — panels never show 'no data' (Pitfall #18 mitigation)"

# Tech tracking
tech-stack:
  added: []  # all deps were added in plan 03-02 (structlog, prometheus-client, prometheus-fastapi-instrumentator)
  patterns:
    - "structlog 3-contextvar pre-stage pattern (request_id firing now; conversation_id + turn_id pre-staged for Phase 4/5 — no retrofit)"
    - "Prometheus collector zero-value pre-stage pattern (Pitfall #18 mitigation — all collectors registered at import time even when no observations occur in current phase)"
    - "prometheus-fastapi-instrumentator deferred-import pattern (import inside register() to keep module-level import graph clean)"
    - "ASGI middleware factory pattern (returns the middleware closure for app.middleware('http') wiring)"

key-files:
  created:
    - "services/backend/app/obs/__init__.py (1 line)"
    - "services/backend/app/obs/logging.py (94 lines)"
    - "services/backend/app/obs/metrics.py (79 lines)"
  modified: []

key-decisions:
  - "Use MutableMapping[str, Any] (not dict[str, Any]) for the structlog processor signature — required by structlog's Protocol so mypy strict accepts the processor in structlog.configure(processors=[...])"
  - "Defer prometheus_fastapi_instrumentator import inside register() — keeps module-level import graph minimal and avoids any chance of circular import"
  - "TURN_BUCKETS / TOOL_BUCKETS as immutable tuples (not lists) — coordinated edit barrier with Phase 8 Grafana provisioning"
  - "FastAPI imported under TYPE_CHECKING only in metrics.py — runtime dep used only for typing the register() parameter"
  - "Counter names declared without _total suffix per prometheus_client convention — exposed series carry the _total suffix automatically (verified: conversations_total, turns_total, tool_calls_total appear correctly in /metrics)"

patterns-established:
  - "3-contextvar correlation chain: ASGI middleware sets request_id; Phase 4 sets conversation_id; Phase 5 sets turn_id — single processor (_add_correlation_ids) reads all three and omits None"
  - "Pitfall #18 mitigation: register collectors with zero observations before the phase that observes them — Grafana panels always find a series"
  - "settings.log_format gates renderer: 'json' (default) → JSONRenderer; 'console' → ConsoleRenderer for dev iteration"
  - "Logging hygiene by convention (no allowlist) — Plan 10 grep gate enforces 'no Authorization / password / JWT body in log call sites'"

requirements-completed: [BEND-04, BEND-05]

# Metrics
duration: ~5 min
completed: 2026-05-03
---

# Phase 03 Plan 07: Observability Surface (structlog + Prometheus collectors) Summary

**3 pre-staged correlation contextvars (request_id, conversation_id, turn_id) + structlog JSON config + 6 Prometheus collectors registered with zero values via prometheus-fastapi-instrumentator — all wired so Plan 08 main.py just imports and calls.**

## Performance

- **Duration:** ~5 min
- **Started:** 2026-05-03T07:48:00Z (approx)
- **Completed:** 2026-05-03T07:53:08Z
- **Tasks:** 2 / 2
- **Files created:** 3 (174 total lines)

## Accomplishments

- Pre-staged the entire observability surface BEFORE Plan 08 main.py wires it — Plan 08 just calls `configure_structlog(settings)` + `register(app)` + `app.middleware('http')(correlation_id_middleware)`
- 3 correlation slots (request_id_var, conversation_id_var, turn_id_var) declared once with the structlog processor that reads them — Phase 4/5 just `.set()` without retrofitting the logging config (D-11)
- 6 Prometheus collectors at module level so prometheus_client's default registry picks them up at import time — Phase 5 RunHooks adds observations into the same Histograms/Counters
- Pitfall #18 (Grafana cold-start) mitigated: every panel in the Phase 8 dashboard finds its series even when the demo is freshly migrated and no traffic has arrived
- ARCHITECTURE 7.2 buckets honored exactly: `TURN_BUCKETS = (0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 60.0)` and `TOOL_BUCKETS = (0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0)`
- mypy strict + ruff clean across all 3 source files

## Task Commits

1. **Task 1: app/obs namespace + logging.py (structlog + 3 contextvars + ASGI middleware factory)** — `6cb22cd` (feat)
2. **Task 2: app/obs/metrics.py with 6 collectors + register() helper** — `7918119` (feat)

_Plan metadata commit follows after this SUMMARY is written._

## Files Created/Modified

- `services/backend/app/obs/__init__.py` (1 line) — Namespace marker; single-line docstring referencing ARCHITECTURE 7.1, 7.2
- `services/backend/app/obs/logging.py` (94 lines) — structlog config with JSON/console renderer per `settings.log_format`; 3 pre-staged ContextVars; `_add_correlation_ids` processor that omits None values; `configure_structlog(settings)` entry point; `make_correlation_id_middleware()` factory returning an async middleware that sets `request_id_var` to a fresh `uuid.uuid4().hex` per request and `reset()`s the token in `finally`
- `services/backend/app/obs/metrics.py` (79 lines) — 6 module-level collectors (1 Gauge + 2 Histograms + 3 Counters); `TURN_BUCKETS` / `TOOL_BUCKETS` immutable tuples; `register(app)` helper mounting `/metrics` via prometheus-fastapi-instrumentator with deferred import inside the function

## Bucket Constants (ARCHITECTURE 7.2)

```python
TURN_BUCKETS: tuple[float, ...] = (0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 60.0)
TOOL_BUCKETS: tuple[float, ...] = (0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0)
```

## Verified Outputs

### Structlog runtime (Task 1 verify command)

```
{"event": "hello", "level": "info", "timestamp": "2026-05-03T07:50:44.610779Z", "request_id": "test-request-id"}
OK
```

JSON renderer is active (default `settings.log_format == "json"`); the ASGI-middleware-set `request_id_var` value appears on the line via the `_add_correlation_ids` processor.

### Prometheus registry (Task 2 verify command)

```
db_pool_in_use (type=gauge)
ai_turn_duration_seconds (type=histogram)
ai_tool_call_duration_seconds (type=histogram)
conversations (type=counter)
turns (type=counter)
tool_calls (type=counter)
```

All 6 custom collectors present in REGISTRY at import time. Note: prometheus_client trims the `_total` suffix from `Metric.name` for Counters (the suffix is added back at scrape time per Prometheus convention — verified via `generate_latest()` showing `conversations_total 0.0` etc.).

### Lint / type exit codes

| Tool | Target | Exit |
|------|--------|------|
| `mypy --strict` | `app/obs` (3 files) | 0 (Success: no issues found in 3 source files) |
| `ruff check`    | `app/obs` (3 files) | 0 (All checks passed) |

## Decisions Made

See `key-decisions` in frontmatter. The most consequential one: switching the structlog processor signature from `dict[str, Any]` (as written in the plan's `<action>` block) to `MutableMapping[str, Any]` to satisfy the structlog Protocol under `mypy --strict`. Behavior is identical at runtime; only the type annotation widens to match what structlog actually accepts.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed structlog processor type signature for mypy strict**

- **Found during:** Task 1 (Create app/obs/logging.py)
- **Issue:** The plan's recommended action block typed `_add_correlation_ids` as `(_logger: Any, _method_name: str, event_dict: dict[str, Any]) -> dict[str, Any]`. mypy --strict rejects this because `structlog.configure(processors=[...])` expects `Callable[[Any, str, MutableMapping[str, Any]], Mapping[str, Any] | str | bytes | bytearray | tuple[Any, ...]]` — the protocol parameter is `MutableMapping`, not `dict`. Without the fix, `make lint-backend` would fail (typing bug that prevents Plan 08 wiring).
- **Fix:** Imported `MutableMapping` from `collections.abc` and changed both the parameter and return type from `dict[str, Any]` to `MutableMapping[str, Any]`. Runtime behavior is unchanged — `dict` is a `MutableMapping` and the in-place mutation pattern still works.
- **Files modified:** `services/backend/app/obs/logging.py` (lines 3, 39, 41)
- **Verification:** `uv run --frozen --extra dev mypy app/obs/logging.py` → "Success: no issues found in 1 source file"; runtime smoke (`structlog.get_logger().info('hello')`) still emits the same JSON line.
- **Committed in:** `6cb22cd` (Task 1 commit)

---

**Total deviations:** 1 auto-fixed (1 bug — typing fix for mypy strict)
**Impact on plan:** Pure correctness fix, zero scope creep. Required to make Plan 08 wiring (which runs mypy at lint time) succeed.

### Acceptance criterion regex note (not a code change)

The Task 2 plan acceptance criterion `grep -c 'TURN_BUCKETS = (0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 60.0)' returns 1` is technically inconsistent with the same plan's recommended `<action>` body, which writes `TURN_BUCKETS: tuple[float, ...] = (0.1, ...)`. The literal value is correct (verified by `grep -F 'TURN_BUCKETS: tuple[float, ...] = (0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 60.0)'` → 1 match). The plan's intent ("buckets honored per ARCHITECTURE 7.2") is satisfied. No code change needed; documented here for the verifier so the regex slip is visible.

## Threat Surface Scan

Scanned both files for new threat surface beyond the plan's `<threat_model>`. None found — the threat register (T-03-07-01..05) covers everything the implementation introduces:

- `T-03-07-01` (logs leak secrets): the only `Authorization` / `password` / `JWT` substrings in the source files are inside the docstring that calls out the Plan 10 grep gate. No log call sites emit secrets.
- `T-03-07-02` (PII in metric labels): all four `labelnames=` occurrences are bounded — `("agent",)` and `("tool", "status")`. Zero PII labels.
- `T-03-07-04` (request_id contextvar leaks across requests): the middleware uses `token = request_id_var.set(...)` and `request_id_var.reset(token)` in `finally`, satisfying the Token-based reset pattern that asyncio context propagation guarantees.

No new flags raised.

## Issues Encountered

None — all blockers (the mypy typing slip) were Rule-1 deviations resolved within the task before commit.

## User Setup Required

None — no external services, no .env changes, no new dependencies. All deps were added in Plan 03-02 (`structlog`, `prometheus-client`, `prometheus-fastapi-instrumentator` already in `services/backend/pyproject.toml`).

## Next Phase Readiness

**Ready for Plan 08 main.py wiring.** Plan 08 imports:

```python
from app.obs.logging import configure_structlog, make_correlation_id_middleware
from app.obs.metrics import register as register_metrics, db_pool_in_use
```

…and at lifespan startup calls `configure_structlog(settings)`, `register_metrics(app)`, `app.middleware('http')(make_correlation_id_middleware())`, plus spawns the 5s `db_pool_in_use` tick task reading `app.state.engine.pool.checkedout()`.

**Phase 4 readiness:** ChatKit handler can `from app.obs.logging import conversation_id_var; conversation_id_var.set(thread_id)` — every log line emitted within that handler's call chain will carry the conversation_id.

**Phase 5 readiness:** PersistRunHooks can `from app.obs.logging import turn_id_var; from app.obs.metrics import ai_turn_duration_seconds, turns_total, ai_tool_call_duration_seconds, tool_calls_total, conversations_total` — turn_id is set on `on_agent_start`; the histograms/counters already exist and just need `.observe()` / `.inc()` calls.

**Phase 8 readiness:** Grafana provisioning JSON points at metrics that already exist with zero values — no "no data" panels (Pitfall #18 mitigated end-to-end).

## Self-Check: PASSED

Verified after writing this SUMMARY:

- `services/backend/app/obs/__init__.py` exists (1 line)
- `services/backend/app/obs/logging.py` exists (94 lines)
- `services/backend/app/obs/metrics.py` exists (79 lines)
- Commit `6cb22cd` present in `git log --all` (Task 1)
- Commit `7918119` present in `git log --all` (Task 2)
- All must_haves verification grep counts pass (request_id_var≥2, conversation_id_var≥2, turn_id_var≥2, db_pool_in_use≥2, ai_turn_duration_seconds≥1, ai_tool_call_duration_seconds≥1, conversations_total≥1, turns_total≥1, tool_calls_total≥1, def register==1, Instrumentator≥1)
- mypy strict + ruff clean on `app/obs` (all 3 files)

---
*Phase: 03-backend-foundations-admin-auth*
*Plan: 07*
*Completed: 2026-05-03*
