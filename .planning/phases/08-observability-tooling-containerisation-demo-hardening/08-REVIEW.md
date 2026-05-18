---
phase: 08-observability-tooling-containerisation-demo-hardening
reviewed: 2026-05-18T00:00:00Z
depth: standard
files_reviewed: 49
files_reviewed_list:
  - .env.example
  - .gitignore
  - FORK_CHECKLIST.md
  - Makefile
  - docker-compose.override.yml
  - docker-compose.yml
  - docs/DEMO-DEVIATIONS.md
  - docs/DEMO.md
  - docs/DOCKER-TROUBLESHOOTING.md
  - docs/testing/llm-mocking.md
  - e2e/conftest.py
  - e2e/pyproject.toml
  - e2e/test_deviation_crm_down.py
  - e2e/test_deviation_empty_conv_list.py
  - e2e/test_happy_path.py
  - infra/grafana/dashboards/agentkit-overview.json
  - infra/grafana/provisioning/dashboards/dashboard.yml
  - infra/grafana/provisioning/datasources/datasource.yml
  - infra/prometheus/prometheus.yml
  - services/backend/app/chatkit/server.py
  - services/backend/app/mock_llm/__init__.py
  - services/backend/app/mock_llm/scenarios.py
  - services/backend/app/mock_llm/streamer.py
  - services/backend/app/seed/conversations.py
  - services/backend/app/seed/run.py
  - services/backend/app/settings.py
  - services/backend/pyproject.toml
  - services/backend/tests/cassettes/__init__.py
  - services/backend/tests/cassettes/conftest.py
  - services/backend/tests/cassettes/test_chatkit_attachment_create.py
  - services/backend/tests/cassettes/test_models_discovery.py
  - services/backend/tests/cassettes/test_runner_run_streamed_shape.py
  - services/backend/tests/foundation/__init__.py
  - services/backend/tests/foundation/test_compose_override_alembic_mount.py
  - services/backend/tests/foundation/test_demo_cold_start.sh
  - services/backend/tests/foundation/test_grafana_dashboard_panels.py
  - services/backend/tests/integration/__init__.py
  - services/backend/tests/integration/conftest.py
  - services/backend/tests/integration/test_mock_llm_streamer.py
  - services/backend/tests/integration/test_seed_conversations.py
  - services/backend/tests/test_chatkit_server_mock_llm_swap.py
  - services/backend/tests/test_settings.py
  - services/crm/app/main.py
  - services/crm/pyproject.toml
  - services/crm/tests/test_metrics_endpoint.py
  - services/user-frontend/src/components/ChatKitPanel.tsx
  - services/user-frontend/src/components/Home.tsx
  - services/user-frontend/src/components/PreChatNameScreen.tsx
  - services/user-frontend/src/components/__tests__/ChatKitErrorFallback.test.tsx
  - services/user-frontend/src/components/__tests__/Home.test.tsx
  - services/user-frontend/src/components/__tests__/PreChatNameScreen.test.tsx
findings:
  blocker: 4
  warning: 8
  info: 6
  total: 18
status: issues_found
---

# Phase 8: Code Review Report

**Reviewed:** 2026-05-18
**Depth:** standard
**Files Reviewed:** 49
**Status:** issues_found

## Summary

Phase 8 introduces a deterministic MOCK_LLM pipeline, the demo conversation seeder,
Prometheus + Grafana provisioning, Playwright E2E suite, and cassette-based schema
sentinels. The diff is large and well-commented; tests are thorough; the prod-guard
extension for MOCK_LLM is correctly wired. The review surfaced four BLOCKER-class
defects in operator-facing surfaces (Makefile `e2e` target, FORK_CHECKLIST coverage,
Prometheus retention env binding, doc commands) and several WARNING-class robustness
issues mostly in the seeder, the cassette redaction posture, and the cold-start
smoke. Quality issues are concentrated in unused/dead test variables and a couple
of off-by-one or misleading comments.

## Blockers

### BL-01: `make e2e` runs dev-compose, not demo-compose; MOCK_LLM env not actually injected

**File:** `Makefile:148-156`

**Issue:** The `e2e` target runs bare `docker compose up -d --wait`, which auto-merges
`docker-compose.override.yml` (dev mode with bind-mounts + Vite dev server on
5173/5174). The plan and DEMO.md state the suite is meant to run against the
production-shape `make demo` (nginx-built static frontends). Additionally, the
target runs `MOCK_LLM=1 uv run pytest -x` — but `MOCK_LLM=1` is set only on the
pytest host process; the backend CONTAINER's `mock_llm` setting comes from its
own `.env`. The Makefile comment instructs the operator to "Set MOCK_LLM=1 in
.env then `make demo` before `make e2e`", but the target then re-`up`s in dev
mode, potentially overriding the running stack. Net effect: an operator
following the help text will get the wrong stack shape AND the e2e suite will
silently hit the real OpenAI API if `.env` still has `MOCK_LLM=0`. The
`MOCK_LLM=1 uv run pytest` prefix is misleading dead syntax.

**Fix:**
```makefile
e2e: ## TEST-04 — Playwright E2E suite (requires MOCK_LLM=1 backend per docs/testing/llm-mocking.md)
	@grep -E '^MOCK_LLM=1$$' .env >/dev/null || \
	  (echo "ERROR: set MOCK_LLM=1 in .env before make e2e (see docs/testing/llm-mocking.md §7)" && exit 1)
	docker compose -f docker-compose.yml up -d --wait    # demo-shape; matches docs
	@cd e2e && uv sync >/dev/null
	@cd e2e && uv run playwright install --with-deps chromium 2>&1 | tail -3
	cd e2e && uv run pytest -x                            # MOCK_LLM in .env, NOT shell prefix
```

### BL-02: `PROMETHEUS_RETENTION` env var is documented but not wired

**File:** `docker-compose.yml:102-107`, `.env.example:73-75`, `FORK_CHECKLIST.md:147-150`

**Issue:** `.env.example` declares `PROMETHEUS_RETENTION=7d` and FORK_CHECKLIST §6
instructs operators: "Retention adjustment... set a matching `PROMETHEUS_RETENTION`
in `.env`." But the Prometheus service in `docker-compose.yml` hardcodes the
flag:
```yaml
command:
  - '--storage.tsdb.retention.time=7d'
```
There is no `${PROMETHEUS_RETENTION}` interpolation. An operator who sets
`PROMETHEUS_RETENTION=30d` in `.env` gets no behavioural change — the var is
ignored. This is a silent footgun for production forks that need longer history,
and a direct contradiction between FORK_CHECKLIST.md and the actual compose
file.

**Fix:**
```yaml
# docker-compose.yml
prometheus:
  command:
    - '--config.file=/etc/prometheus/prometheus.yml'
    - '--storage.tsdb.retention.time=${PROMETHEUS_RETENTION:-7d}'
    - '--web.enable-lifecycle'
```
Add `prometheus` to an `env_file: .env` declaration (or rely on Compose's
top-level env interpolation, which already supports `${VAR:-default}`).

### BL-03: `verify-seam` sed regex is broken — won't delete the `crm:` service block

**File:** `Makefile:215-226`

**Issue:** The `verify-seam` target tries to strip the `crm:` Compose service
block via this sed pattern:
```
sed -i.bak -E '/^[[:space:]]{2}crm:[[:space:]]*$/,/^[[:space:]]{0,2}[a-zA-Z]/{ /^[[:space:]]{0,2}[a-zA-Z]/!d; /^[[:space:]]{2}crm:[[:space:]]*$$/d; }'
```
The address range `/^  crm:$/,/^[ ]{0,2}[a-zA-Z]/` includes BOTH endpoints. The
inner block deletes lines that do NOT match the next-service header, then
deletes the `crm:` header. The final line — the next service header — is NEVER
deleted, but the deletion of every non-matching line inside the range also
includes the line `  crm:` (matched separately) and the next-service header
(left alone). However, when sed sees the START line `  crm:`, the
"!d" predicate fires because that line doesn't match `^[ ]{0,2}[a-zA-Z]` —
wait, yes it does (`  crm:` matches `^[ ]{2}[a-zA-Z]`), so the !d predicate
DOESN'T delete it, then the `; /^  crm:$/d` arm deletes it. OK so the start
is removed. But the END line (next service header) matches the address-range
terminator AND `^[ ]{0,2}[a-zA-Z]`, so the !d predicate is true (skip delete),
and the line stays. That part is fine.

However: there's no `crm:` block in `docker-compose.override.yml` after the
override.yml's `crm:` block — it's followed by `user-frontend:`. The first
`/^[ ]{0,2}[a-zA-Z]/` after `crm:` in override.yml is `user-frontend:` —
fine.

The REAL bug: in `docker-compose.yml`, the `crm:` service block is followed by
`user-frontend:`. But between them are commented lines (`# external 8001...`),
blank lines, and the next block. Lines BEFORE the inner-block exits the address
range that match `^[ ]{0,2}[a-zA-Z]` (e.g. `  user-frontend:`) terminate the
range. But what if the file uses tabs anywhere, or if a service has trailing
whitespace? `^[[:space:]]{2}crm:[[:space:]]*$` requires exactly two leading
spaces — if anyone reformats with 4-space indent or uses tabs (Compose tolerates
either), the regex silently no-ops and `docker compose -f docker-compose.yml
config --quiet` passes anyway because the `crm:` block isn't a syntax error,
just orphaned. The test then "PASSes" while actually proving nothing.

Also, the regex doesn't anchor on `^[ ]{2}` for the NEXT service — it matches
`^[ ]{0,2}` which permits zero-indent matches. A top-level key like `volumes:`
or `networks:` (which appear later in `docker-compose.yml`) will satisfy
`^[ ]{0,2}[a-zA-Z]` and terminate the range prematurely — but only if no other
two-space-indented service comes first. Today `crm:` is followed by
`user-frontend:` so it works by accident; reorder services and the seam test
breaks. Most importantly the test has no positive control verifying the `crm:`
block actually disappeared — `docker compose config --quiet` returns 0 even if
the block stays.

**Fix:** Either use Python's PyYAML in-container (the comment claims it's not
available, but `docker compose exec backend uv run python -c '...'` would work
fine and is already used by other targets), or — at minimum — add a positive
assertion after the sed: `grep -E '^[[:space:]]+crm:[[:space:]]*$' docker-compose.yml && exit 1`.

### BL-04: `docs/DEMO-DEVIATIONS.md` "block api.openai.com" command is non-functional

**File:** `docs/DEMO-DEVIATIONS.md:21-23`

**Issue:** The doc instructs operators to simulate an OpenAI outage with:
```
sudo route add 127.0.0.1 api.openai.com
```
This command is syntactically backwards on every common OS:
- macOS `route add`: `sudo route add -host <destination> <gateway>` — args are
  `destination gateway`, not `gateway destination`.
- Linux iproute2: `ip route add` syntax is different again.
- Neither accepts a DNS hostname (`api.openai.com`) — both require a numeric
  IP/CIDR. The hostname won't be resolved by `route`.

An operator following this verbatim gets `route: bad address: api.openai.com`
and assumes the demo deviation tooling is broken. The intended approach is to
add a `127.0.0.1 api.openai.com` line to `/etc/hosts`, OR add an iptables/pf
DROP rule for the resolved IP. Either way, the current command is unusable.

**Fix:**
```markdown
- [ ] **OpenAI 5xx during a turn** — Simulate by mapping the OpenAI API host to
      a black hole. Add this line to `/etc/hosts` (requires sudo):
      ```
      127.0.0.1 api.openai.com
      ```
      Restart the backend container so its DNS cache reloads:
      `docker compose restart backend`. Send a chat message; ChatKit's
      `onError` should render `ChatKitErrorFallback` with a retry button.
      Remove the `/etc/hosts` line and restart afterwards.
```

## Warnings

### WR-01: `test_deviation_crm_down.py` collects console errors but never asserts on them

**File:** `e2e/test_deviation_crm_down.py:55-87`

**Issue:** The test registers a console-error collector (`console_errors`,
`_collect_console_error`) and binds it via `page.on("console", ...)`, but the
list is never asserted on at the end of the test. The empty-list test
(`test_deviation_empty_conv_list.py:45`) asserts `not console_errors`; the
CRM-down test does not. Either the collection is dead code, or the test
intends to check "no console errors during graceful degradation" and is
silently passing on UIs that throw console errors. The latter is the more
defensible reading — this is the entire point of the deviation test.

**Fix:** Add at the end of `test_user_chat_handles_crm_down_gracefully`:
```python
# Permit at most known-benign network errors; fail on any non-network console error.
non_network_errors = [
    e for e in console_errors
    if "Failed to fetch" not in e and "NetworkError" not in e
]
assert not non_network_errors, f"Unexpected console errors during CRM-down: {non_network_errors}"
```
Or remove the unused `console_errors` collector entirely if intentional.

### WR-02: `_drive_mock_scenario` builds `UserSession` with `iat=now_unix` even when seeding 30-day-old conversations

**File:** `services/backend/app/seed/conversations.py:316-322`

**Issue:** When the seeder backfills a 30-day-old conversation, the synthetic
`UserSession` is constructed with `iat=int(time.time())` and `exp=now+3600`.
The `iat` value is then immediately consumed by `PersistRunHooks` to mint
Turn rows whose `started_at` is later backdated. PersistRunHooks does not (per
the code path shown) consult `user_session.iat`, but a future hook
implementation that reads `iat` for "minutes since session start" telemetry
will silently treat every seeded conversation as starting at NOW. The seed
data would look wrong on day-1 metrics that key off `iat - started_at`
deltas. Defensive fix: thread `recipe.started_at` into the synthetic
UserSession so all timestamps are consistent.

**Fix:**
```python
session_iat = int(recipe.started_at.timestamp())
user_session = UserSession(
    conversation_id=conv_id,
    user_name=recipe.user_name,
    iat=session_iat,
    exp=session_iat + 3600,
)
```

### WR-03: Cassette redaction filters do not strip the `OpenAI-Project` header

**File:** `services/backend/tests/cassettes/conftest.py:23-29`

**Issue:** The `vcr_config.filter_headers` strip `authorization`,
`openai-organization`, `x-api-key`, `cookie`, `set-cookie`. The Phase 8
plan and `docs/testing/llm-mocking.md` §3 (Layer 3) explicitly call out
`OpenAI-Project` as one of the four credentialed headers that MUST be
redacted before commit (alongside Authorization, OpenAI-Organization,
Set-Cookie). It is missing. Modern OpenAI SDK versions send
`OpenAI-Project: proj_...` automatically when the env carries a project id;
that token tied to a real project may be sensitive (org-level access
boundaries, billing identifiers). The `_enforce_redaction_on_commit`
fixture only asserts `authorization` is present — it won't catch this
gap.

**Fix:**
```python
"filter_headers": [
    ("authorization", "REDACTED"),
    ("openai-organization", "REDACTED"),
    ("openai-project", "REDACTED"),     # <-- ADD
    ("x-api-key", "REDACTED"),
    "cookie",
    "set-cookie",
],
```
Also extend `_enforce_redaction_on_commit` to assert all four are present.

### WR-04: `test_demo_cold_start.sh` hard-fails on 30s budget — image pull on slow CI/laptop will mis-attribute

**File:** `services/backend/tests/foundation/test_demo_cold_start.sh:42-77`

**Issue:** The script uses `set -euo pipefail` (good) and starts a 30s timer
the instant `make demo` is invoked. `make demo` itself executes
`docker compose -f docker-compose.yml up -d --build`. On a cold-start with
images not cached (the script also documents `PREWARM=1` for that), `--build`
can take several minutes pulling base images. If the operator forgets the
`PREWARM=1`, the script hard-fails at 30s with a generic "service unreachable"
message that hides the real cause (image pull). The current "FAIL" output
is undifferentiated from a genuine cold-start regression.

Two minor follow-on issues:
- `cd "$(dirname "$0")/../../../.."` — four `..` segments are correct from
  `services/backend/tests/foundation/`, but a refactor of test layout could
  silently misplace this. A `[ -f docker-compose.yml ]` guard after the cd
  would catch it.
- `make clean` runs unconditionally unless `SKIP_CLEAN=1`. Combined with
  `make demo` building images, this destroys volume state — operators may not
  realise the SC#1 smoke is destructive on first read despite the script
  header warning.

**Fix:**
```bash
# After cd into repo root:
[ -f docker-compose.yml ] || { echo "[smoke] FATAL: not at repo root"; exit 2; }

# Differentiate timeout from missing-image:
if ! docker compose -f docker-compose.yml config --quiet >/dev/null 2>&1; then
  echo "[smoke] compose file invalid; bailing before timing"; exit 2
fi
if [ "${PREWARM:-0}" != "1" ] && ! docker compose ps --format json >/dev/null 2>&1; then
  echo "[smoke] WARN: PREWARM=0 and no cached images detected; pull-time will count toward SC#1"
fi
```

### WR-05: `_run_conversations` is dispatched but not advertised in usage messages

**File:** `services/backend/app/seed/run.py:55-73`

**Issue:** The `Usage:` SystemExit message at line 57 lists subcommands as
`admin, agents, wipe-agents` — missing `conversations`. The "Unknown
subcommand" error at line 72 correctly lists all four. The Usage line
diverges. An operator running `python -m app.seed.run` with no args sees
only three commands and may try a different incantation to seed conversations.
Same fix as the unknown-subcommand path.

**Fix:**
```python
raise SystemExit(
    "Usage: python -m app.seed.run <subcommand>; "
    "valid subcommands: admin, agents, wipe-agents, conversations",
)
```

### WR-06: `mock_run_streamed`'s `_infer_scenario` has a hidden `else` order-dependence trap

**File:** `services/backend/app/mock_llm/streamer.py:226-261`

**Issue:** `_infer_scenario` performs keyword routing on lowered concatenated
text. The Ukrainian keyword `повернення` (return) is checked first; `скасув`
(cancel) second; `знайти` (search) third; default → order-status. A user
message like "Я хочу скасувати повернення" ("I want to cancel the return")
contains BOTH keywords; the first-match rule routes to RETURN_INITIATE even
though the user explicitly said "cancel". This is fine for a deterministic
mock — but only as long as the Playwright tests stick to keywords that don't
overlap. There's no test enforcing the no-overlap invariant. A future
scenario added to `scenarios.py` could trip this silently.

Additionally: the local `from app.mock_llm.scenarios import ...` inside the
function (line 237) imports only four scenarios — the other three
(ATTACHMENT, LONG_MULTI_TURN, SLOW_TOOL) cannot be inferred from text and
must be passed explicitly. The function silently routes the seeder's
SCENARIO_ATTACHMENT-shaped user_text to SCENARIO_ORDER_STATUS by default.
That's correct for the seeder (which always passes `scenario=` explicitly),
but if Playwright ever tries to type the attachment scenario's user_text
expecting attachment routing, it'll get order-status. Document or guard.

**Fix:** Add a unit test asserting no two scenarios share a keyword, and add
a docstring NOTE that ATTACHMENT/LONG_MULTI_TURN/SLOW_TOOL require explicit
`scenario=` pass-through.

### WR-07: Test stub agent uses `gpt-5.4` model literal that the dynamic-discovery contract forbids hardcoding

**File:** `services/backend/tests/integration/test_mock_llm_streamer.py:133`, `services/backend/tests/test_chatkit_server_mock_llm_swap.py:104`, `services/backend/tests/cassettes/test_runner_run_streamed_shape.py:40`, `services/backend/app/seed/conversations.py:343`

**Issue:** CLAUDE.md explicitly says: "Models are loaded dynamically from
OpenAI's `/v1/models` at startup. No hardcoded model IDs in admin selectors."
While the convention is about admin SELECTORS not test stubs, hardcoded
`gpt-5.4` (and `gpt-5.4-mini` in cassette test) literals scattered across four
files create maintenance friction: when GPT-5 is retired or renamed, this
becomes a multi-file find-replace. The cassette test (`test_runner_run_streamed_shape.py:40`)
will also silently break the next time `gpt-5.4-mini` is retired by OpenAI —
the cassette would replay fine but a re-record attempt would 4xx.

**Fix:** Centralise the test model literal in a `tests/conftest.py` constant:
```python
# tests/conftest.py
TEST_AGENT_MODEL = "gpt-5.4"     # adjust on intentional model upgrade
TEST_AGENT_MODEL_MINI = "gpt-5.4-mini"
```
Import in the four sites. Mirror `MAX_TURNS_PER_RUN` constant pattern.

### WR-08: `_StubTool` slots'd-and-frozen with `name` field shadows the Tool ABC's `name` property

**File:** `services/backend/app/mock_llm/streamer.py:85-94`

**Issue:** `_StubTool` is a `@dataclass(frozen=True, slots=True)` with a single
`name: str` field. PersistRunHooks reads `tool.name` and that works fine —
but `_StubTool` does NOT type-check against `agents.Tool` (the protocol the
real Runner passes). Any future hook that does `isinstance(tool, FunctionTool)`
or reads `tool.params_json_schema` will explode with AttributeError. The
docstring says "PersistRunHooks reads only `.name`" — that's a runtime
assertion, not a static guarantee. A future change to PersistRunHooks that
adds e.g. `tool.params_json_schema` to a log line will silently fail in
production (where the SDK supplies it) AND mock-mode (where it doesn't), but
in MOCK_LLM mode the AttributeError will surface during seed-time, while in
prod it'll be a runtime crash. The contract should be enforced.

**Fix:** Either subclass `agents.Tool` with NotImplementedError on every
unused method, OR add a regression test that imports the real `Tool`
attribute surface and `pytest.fail`s when PersistRunHooks reads anything
beyond `.name`.

## Info

### IN-01: Test stubs use `model="gpt-5.4"` instead of the dynamic-discovery cache

**File:** Multiple (see WR-07)

**Issue:** Cosmetic duplication of model literals — same root cause as WR-07,
flagged separately because it isn't a correctness bug today.

### IN-02: `from __future__ import annotations` missing in cassette tests

**File:** `services/backend/tests/cassettes/test_models_discovery.py:8-12`, `services/backend/tests/cassettes/test_chatkit_attachment_create.py:11-12`

**Issue:** Both files HAVE the import — false alarm. Verified after re-read;
no fix needed. (Kept in INFO so reviewers don't re-flag.)

### IN-03: `_strip_unknown_tag` returns `None` for non-scalar/sequence/mapping nodes

**File:** `services/backend/tests/foundation/test_compose_override_alembic_mount.py:28-35`

**Issue:** The fallback `return None` for unknown YAML node types is unreachable
in practice (PyYAML only emits scalar/sequence/mapping), but if a future YAML
spec adds a fourth node kind the helper silently drops it. A `raise
yaml.YAMLError(...)` would surface the surprise. Defensive but low priority.

**Fix:** Change `return None` to a typed raise so the contract is explicit.

### IN-04: `print()` for seed logging instead of `structlog` / logger

**File:** `services/backend/app/seed/conversations.py:236-240`, `services/backend/app/seed/run.py:78,91,107,138,165,197,210`

**Issue:** The seed scripts use `print()` for progress reporting. The rest of
the backend uses `structlog` with JSON output (per CLAUDE.md / settings
`log_format=json`). Mixing `print()` output into a JSON-line log stream
breaks log aggregators (Loki, ELK) that parse one JSON document per line.
Consistent for operator UX, inconsistent for log pipelines.

**Fix:** Replace `print(...)` with `logger.info(...)` after adding a module
logger. Keep `print` in `__main__` blocks if you want stdout for the
operator running the make target manually.

### IN-05: Dead reference comment in `_drive_mock_scenario` mentions "stream_events" tests

**File:** `services/backend/app/seed/conversations.py:325-329`

**Issue:** Inline comment says "Mirrors
``tests/integration/test_mock_llm_streamer.py::_build_agent_kit_context``."
That helper exists; comment is correct. Flagged only because the comment
duplicates the function's docstring two paragraphs above — minor noise.

### IN-06: `print` formatting in `_run_conversations` has trailing comma + multi-line concat

**File:** `services/backend/app/seed/conversations.py:236-240`

**Issue:** The progress print uses string concatenation across three lines with
a trailing comma. Functionally correct (Python concatenates adjacent string
literals); stylistically inconsistent with the rest of the codebase which
uses f-strings on single lines (or three-line `f"""` blocks). Reformat for
readability.

---

_Reviewed: 2026-05-18_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
