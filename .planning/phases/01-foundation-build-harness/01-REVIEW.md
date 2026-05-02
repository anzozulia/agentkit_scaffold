---
phase: 01-foundation-build-harness
reviewed: 2026-05-02T10:37:57Z
depth: standard
files_reviewed: 71
files_reviewed_list:
  - .editorconfig
  - .env.example
  - .gitignore
  - .pre-commit-config.yaml
  - docker-compose.override.yml
  - docker-compose.yml
  - docs/adr/0001-org-id-convention.md
  - docs/branching.md
  - docs/testing/llm-mocking.md
  - FORK_CHECKLIST.md
  - infra/.gitkeep
  - Makefile
  - README.md
  - scripts/.gitkeep
  - scripts/ban-runner-run-sync.sh
  - services/admin-frontend/.dockerignore
  - services/admin-frontend/.prettierrc.json
  - services/admin-frontend/Dockerfile
  - services/admin-frontend/eslint.config.js
  - services/admin-frontend/index.html
  - services/admin-frontend/nginx.conf
  - services/admin-frontend/package.json
  - services/admin-frontend/postcss.config.js
  - services/admin-frontend/README.md
  - services/admin-frontend/src/App.tsx
  - services/admin-frontend/src/index.css
  - services/admin-frontend/src/main.tsx
  - services/admin-frontend/src/vite-env.d.ts
  - services/admin-frontend/tsconfig.json
  - services/admin-frontend/tsconfig.node.json
  - services/admin-frontend/vite.config.ts
  - services/backend/.dockerignore
  - services/backend/app/__init__.py
  - services/backend/app/main.py
  - services/backend/Dockerfile
  - services/backend/pyproject.toml
  - services/backend/README.md
  - services/backend/tests/__init__.py
  - services/backend/tests/conftest.py
  - services/backend/tests/test_health.py
  - services/crm/.dockerignore
  - services/crm/app/__init__.py
  - services/crm/app/main.py
  - services/crm/Dockerfile
  - services/crm/pyproject.toml
  - services/crm/README.md
  - services/crm/tests/__init__.py
  - services/crm/tests/conftest.py
  - services/crm/tests/test_health.py
  - services/user-frontend/.dockerignore
  - services/user-frontend/.prettierrc.json
  - services/user-frontend/Dockerfile
  - services/user-frontend/eslint.config.js
  - services/user-frontend/index.html
  - services/user-frontend/nginx.conf
  - services/user-frontend/package.json
  - services/user-frontend/postcss.config.js
  - services/user-frontend/README.md
  - services/user-frontend/src/App.tsx
  - services/user-frontend/src/index.css
  - services/user-frontend/src/main.tsx
  - services/user-frontend/src/vite-env.d.ts
  - services/user-frontend/tailwind.config.js
  - services/user-frontend/tsconfig.json
  - services/user-frontend/tsconfig.node.json
  - services/user-frontend/vite.config.ts
  - tests/foundation/README.md
  - tests/foundation/test_demo_health.sh
  - tests/foundation/test_precommit_prettier.sh
  - tests/foundation/test_precommit_ruff.sh
  - tests/foundation/test_precommit_run_sync_ban.sh
  - tests/foundation/test_precommit_secret.sh
findings:
  critical: 4
  warning: 9
  info: 7
  total: 20
status: issues_found
---

# Phase 1: Code Review Report

**Reviewed:** 2026-05-02T10:37:57Z
**Depth:** standard
**Files Reviewed:** 71
**Status:** issues_found

## Summary

Phase 1 lays a thoughtful foundation: well-structured Compose split, hardened
multi-stage Python Dockerfiles with a non-root user, locked `pyproject.toml`
versions, layered LLM-mocking strategy, ADR for `org_id`, and several smart
pre-commit guards (gitleaks, run_sync ban). The convention work is largely
sound.

However, the **runtime/dev container plumbing is broken in multiple
load-bearing places**, which means the documented developer entrypoints
(`make demo`, `make dev`, `make test-backend`, `make lint-backend`,
`make fmt-backend`) cannot succeed as-shipped. The most damaging finding
is BLOCKER CR-01: the runtime image of the Python services does not
include the `uv` binary, yet every Make target and the dev override use
`uv run …`. The result is that nothing executes inside the containers
beyond the bare `uvicorn` CMD baked into the production CMD.

Additional BLOCKER-level issues: the admin-frontend `vite.config.ts`
hard-codes `port: 5173` with `strictPort: true` even though the dev
override runs it on `5174` (Vite will refuse to start), the
admin-frontend `eslint.config.js` imports `@eslint/js` which is missing
from `package.json` (the lint hook will hard-fail on `npm install`),
and the gitleaks fixture string `sk-proj-…48hex…` is committed into
`tests/foundation/test_precommit_secret.sh` with no `.gitleaks.toml`
allow-list, so any future commit touching that file will be blocked
by the very gitleaks hook the fixture is supposed to validate.

Warnings cluster around documentation/Makefile drift (READMEs reference
`make dev-<service>` targets that don't exist), `.gitignore` taxonomy
(parsed_data placed under "Env files"), `.dockerignore` excluding
`tests/` even though dev-mode mounts them at runtime, and the
`make demo` health probe in the test harness using a hard-coded 60s
sleep with no observability into which container is unhealthy.

## Critical Issues

### CR-01: Runtime image lacks `uv` binary, breaking `make dev` + every per-service `uv run …` Make target

**Files:**
- `services/backend/Dockerfile:9, 16, 23-30`
- `services/crm/Dockerfile:9, 16, 22-29`
- `Makefile:64, 68, 80, 83, 94, 97`
- `docker-compose.override.yml:13, 21`

**Issue:** Both Python Dockerfiles install the `uv` binary in the
**builder** stage (`COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv`)
but the **runtime** stage (the one Compose actually runs) starts from
a fresh `python:3.13-slim-bookworm` and copies only `/app/.venv` and
`/app/app`. As a result, `which uv` inside the running container fails.

This breaks the entire dev workflow because **every** documented Make
target relies on `uv run …` being available in the container:

- `Makefile:64` `lint-backend`: `docker compose exec -T backend uv run ruff check .` → "uv: not found"
- `Makefile:68` `lint-crm`:     `docker compose exec -T crm     uv run ruff check .` → "uv: not found"
- `Makefile:80` `fmt-backend`:  `docker compose exec -T backend uv run ruff format .` → "uv: not found"
- `Makefile:94` `test-backend`: `docker compose exec -T backend uv run pytest`        → "uv: not found"
- `docker-compose.override.yml:13/21` (`make dev` mode):
  `command: uv run uvicorn app.main:app …` → container CrashLoop on boot.

The production CMD itself works only because it bypasses `uv run` and
calls `uvicorn` directly through the venv on PATH (line 30 backend, 29
crm). That's the only thing keeping `make demo` from completely failing.

Additionally, even if `uv` were on PATH, the runtime image was synced
with `uv sync --frozen --no-dev`, so `pytest`, `ruff`, `mypy`, and
`httpx` are absent from `/app/.venv`. Any of the test/lint/fmt targets
would still 127-fail on the missing tool even with `uv` available.

**Fix:** Either (a) add `uv` and a dev-deps install path to the runtime
image (gated on `ENVIRONMENT != production`), or (b) keep the runtime
lean and run tests/lint/fmt against a separate dev image / sidecar
container. Concrete patch for option (a) — minimum viable:

```dockerfile
# services/backend/Dockerfile (runtime stage, after line 19)
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
# … keep existing useradd / venv copy / EXPOSE …
# Re-sync WITH dev deps when running from dev-mode override
# (override.yml mounts pyproject.toml + uv.lock; dev sync happens at container start)
```

And in `docker-compose.override.yml`:

```yaml
backend:
  command: >
    sh -c "uv sync --frozen && uv run uvicorn app.main:app
           --host 0.0.0.0 --port 8000 --reload --reload-dir /app/app"
```

For the test/lint/fmt Make targets, gate them on dev mode or run them
in a one-shot `--rm` builder image instead of `exec`-ing into the
runtime container:

```makefile
test-backend:
	docker compose run --rm --no-deps backend uv run pytest
```

Until this is fixed, every "Quality" Make target is broken end-to-end.
This contradicts README.md:33 ("Run `make help` to see every documented
Make target") and FOUND-08 acceptance.

---

### CR-02: admin-frontend `vite.config.ts` declares `port: 5173 strictPort: true`, but dev override runs it on 5174 — Vite hard-aborts at start

**File:** `services/admin-frontend/vite.config.ts:7-15`

**Issue:** The admin-frontend's Vite config:

```ts
server: {
  host: '0.0.0.0',
  port: 5173,
  strictPort: true,
},
preview: {
  host: '0.0.0.0',
  port: 5173,
},
```

But `docker-compose.override.yml:46` launches it with
`npm run dev -- --host 0.0.0.0 --port 5174`. The `--port 5174` CLI flag
overrides the config's 5173, so the actual dev server binds to 5174
correctly. However:

1. With `strictPort: true`, if anything else (e.g., a stale
   user-frontend container, or a host process) is on 5174, the server
   exits instead of falling back. The `strictPort` setting is meant to
   fail loudly when the **intended** port collides — but the intended
   port in the config is 5173, which is the user-frontend's port. The
   semantics are now inverted: the safety net guards the wrong number.
2. Anyone running `npm run dev` *outside* docker-compose (e.g.,
   following the eslint/Prettier pre-commit hook trail manually, or a
   developer running plain Vite locally) will get the admin server on
   5173, colliding with the user-frontend.
3. `make demo` mode does not use `npm run dev` — it builds with
   `vite build` and serves through nginx — so this only manifests in
   `make dev`, but that's the documented hot-reload entrypoint.

The admin's config is a copy-paste of the user-frontend's; the port
value was never updated.

**Fix:** Update both `server.port` and `preview.port` in
`services/admin-frontend/vite.config.ts` to `5174`:

```ts
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react-swc';

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5174,
    strictPort: true,
  },
  preview: {
    host: '0.0.0.0',
    port: 5174,
  },
});
```

Then drop `--port 5174` from `docker-compose.override.yml:46` (let the
config drive the port) — the `--port 5173` flag on the user-frontend
on line 32 also becomes redundant once both configs match the intended
ports. This removes the inversion and makes plain `npm run dev`
correct without the override.

---

### CR-03: admin-frontend `eslint.config.js` imports `@eslint/js` which is NOT declared in `package.json` — `npm install` then `npm run lint` will fail at module-resolution time

**Files:**
- `services/admin-frontend/eslint.config.js:1`
- `services/admin-frontend/package.json:13-33`
- `.pre-commit-config.yaml:65-70`

**Issue:** The admin-frontend's flat-config ESLint setup begins with:

```js
import js from '@eslint/js';
// …
rules: {
  ...js.configs.recommended.rules,
  // …
}
```

But `services/admin-frontend/package.json` lists no `@eslint/js`
dependency anywhere — neither in `dependencies` nor `devDependencies`.
The user-frontend's `package.json:27` correctly includes
`"@eslint/js": "^9.0.0"`; this declaration was dropped on the
admin-frontend during copy-paste.

Concrete failure mode:
1. `make dev` runs `npm install` inside the container.
2. ESLint runs through the pre-commit hook
   (`.pre-commit-config.yaml:67`: `docker compose exec -T admin-frontend npm run lint`).
3. ESLint loads `eslint.config.js`, hits the `import js from '@eslint/js'`
   line, throws `ERR_MODULE_NOT_FOUND` because `@eslint/js` is not in
   `node_modules` (npm doesn't pull undeclared transitives that satisfy
   sibling configs).
4. Pre-commit blocks every TS/TSX commit with an opaque docker-compose
   error.

There is a slim chance that `eslint-plugin-react-hooks` or the TS
plugin transitively pulls in `@eslint/js` and node module resolution
finds it anyway, but relying on a transitive is not acceptable; future
plugin upgrades will surface as a phantom regression.

**Fix:** Add `@eslint/js` to the admin-frontend's `devDependencies`,
matching the user-frontend version:

```json
"devDependencies": {
  // … existing entries …
  "@eslint/js": "^9.0.0",
  // …
}
```

Then re-run `npm install` (or rebuild) so `package-lock.json` records
it, and re-run the hook.

---

### CR-04: gitleaks fixture string committed in test script with no `.gitleaks.toml` allowlist — gitleaks pre-commit hook will block any future edit to the file that's testing the hook

**Files:**
- `tests/foundation/test_precommit_secret.sh:39`
- `.pre-commit-config.yaml:73-79`
- (no file at) `.gitleaks.toml`

**Issue:** Line 39 of the secret-fixture script literally embeds a
fake-but-format-valid OpenAI key:

```bash
OPENAI_API_KEY = "sk-proj-1234567890abcdef1234567890abcdef1234567890abcdef"
```

The string is intentionally calibrated to trigger gitleaks' default
OpenAI rule (`sk-…` followed by a long alnum tail). The
pre-commit-config inline comment on lines 78-79 acknowledges:

```yaml
# Custom .gitleaks.toml at repo root can extend or allow-list false positives.
```

…but no such `.gitleaks.toml` exists in the repo. Result:

1. The fixture was committed before the `gitleaks` hook was wired,
   so it sneaked in (commit `c6d8550`).
2. The next time **any** modification touches
   `tests/foundation/test_precommit_secret.sh`, pre-commit runs
   gitleaks on the diff. gitleaks scans the file content (not just
   the diff) by default, hits line 39, and blocks the commit.
3. Worse, gitleaks `pre-commit run --all-files` (a typical first-run
   ritual after `pre-commit install`) will block immediately on
   this file even if the developer only intended to install hooks.

The fixture file is intended to test the secret-scan hook by writing
a *different* `_test_leak.py` to the index — not by being a leak
itself.

**Fix:** Add `.gitleaks.toml` at repo root with an allow-list rule
for this fixture path:

```toml
# .gitleaks.toml
[extend]
useDefault = true

[[allowlists]]
description = "Phase 1 fixture: deliberate fake OpenAI key inside the script that tests gitleaks fires"
paths = [
  '''tests/foundation/test_precommit_secret\.sh''',
]
# Anchor to the specific fixture string so accidental real leaks here still get caught
regexes = [
  '''sk-proj-1234567890abcdef1234567890abcdef1234567890abcdef''',
]
```

Alternatively, refactor the fixture to **build** the trigger string
from non-matching parts (`echo "sk-" "proj-" "$(printf '0123456789abcdef%.0s' {1..3})"`)
so the literal substring `sk-proj-…` never appears as one token in
the source file.

This is BLOCKER because Phase 1 acceptance includes
"`pre-commit run --all-files` is green" (FOUND-05c semantics) — and
right now it cannot be.

## Warnings

### WR-01: `make demo` health-probe sleeps 60s with no incremental progress and no per-container failure attribution

**File:** `tests/foundation/test_demo_health.sh:18-19, 24-26`

**Issue:** The phase acceptance test for FOUND-08a runs:

```bash
echo "[2/3] waiting 60s for healthchecks to settle"
sleep 60
```

…and then probes container health states. The 60 s figure is documented
("generous but not infinite, Pitfall E") but problematic:

1. On a slow laptop with cold initdb, 60 s may be too short — the test
   will report a false negative without surfacing which container is
   actually pending. There is no retry loop.
2. On a fast machine, the test always pays the full 60 s — there's no
   "exit early when all healthy" check.
3. If a single container crashes (CR-01: backend in dev mode), the test
   reports `5 healthy` and dumps `--tail=30` per container — but the
   fail message doesn't single out the missing container, just dumps
   all logs.

A polling loop of `until`/`while` with a bounded total budget and per-
container reporting would be ~10 lines and dramatically improve
debuggability.

**Fix:**

```bash
TIMEOUT=120
INTERVAL=3
deadline=$((SECONDS + TIMEOUT))
while [[ $SECONDS -lt $deadline ]]; do
  ACTUAL_HEALTHY=$(docker compose -f docker-compose.yml ps -q \
    | xargs -r docker inspect --format '{{.Name}} {{.State.Health.Status}}' \
    | awk '$2=="healthy"' | wc -l | tr -d ' ')
  if [[ "${ACTUAL_HEALTHY}" -ge "${EXPECTED_HEALTHY}" ]]; then
    echo "PASS: ${ACTUAL_HEALTHY} containers healthy after $((SECONDS))s"
    docker compose -f docker-compose.yml ps --format "table {{.Service}}\t{{.Status}}"
    exit 0
  fi
  sleep "$INTERVAL"
done
echo "FAIL: only ${ACTUAL_HEALTHY}/${EXPECTED_HEALTHY} healthy after ${TIMEOUT}s"
docker compose -f docker-compose.yml ps -q \
  | xargs -r docker inspect --format '{{.Name}}: {{.State.Health.Status}}'
docker compose -f docker-compose.yml logs --tail=30
exit 1
```

---

### WR-02: Per-service READMEs reference `make dev-<service>` targets that don't exist in the Makefile

**Files:**
- `services/backend/README.md:8`
- `services/crm/README.md:11`
- `services/user-frontend/README.md:9`
- `services/admin-frontend/README.md:11`
- `FORK_CHECKLIST.md:22`
- `Makefile` (no targets)

**Issue:** Every per-service README lists per-service Make targets:

```
- Per-service Make targets: `make dev-backend`, `make test-backend`,
  `make lint-backend`, `make fmt-backend`.
```

`make dev-backend`, `make dev-crm`, `make dev-user-frontend`, and
`make dev-admin-frontend` are documented but **none** of them exist in
the Makefile. `FORK_CHECKLIST.md:22` also tells fork operators to
"Delete `make … make dev-crm` targets from the Makefile" — there is
nothing there to delete.

Documentation drift like this is high-cost in a scaffold: forks copy
the READMEs verbatim and will discover the gap only when running the
documented commands.

**Fix:** Either implement the targets (preferred — they're trivial
single-service `docker compose up -d <svc>` aliases), or remove the
references from the READMEs. Suggested Makefile additions:

```makefile
.PHONY: dev-backend dev-crm dev-user-frontend dev-admin-frontend
dev-backend: ## Bring up only backend with dev override
	docker compose up -d --build backend
dev-crm: ## Bring up only crm with dev override
	docker compose up -d --build crm
dev-user-frontend: ## Bring up only user-frontend (Vite hot-reload)
	docker compose up -d --build user-frontend
dev-admin-frontend: ## Bring up only admin-frontend (Vite hot-reload)
	docker compose up -d --build admin-frontend
```

---

### WR-03: `.dockerignore` excludes `tests/` from build context for backend + crm, but `make dev` mounts the tests directory at runtime — incoherent intent and bind-mount inflation

**Files:**
- `services/backend/.dockerignore:8`
- `services/crm/.dockerignore:8`
- `docker-compose.override.yml:10, 18`

**Issue:** `services/{backend,crm}/.dockerignore` excludes `tests/` from
the Docker build context (line 8). This is correct for the production
runtime image (don't bake tests into the shipped artefact). But:

1. The dev override line 10/18 bind-mounts
   `./services/backend/tests:/app/tests`. The volume mount works at
   `docker compose up` time, not at build time — so the tests directory
   is exposed to the running container despite being excluded from the
   image build context.
2. This dual-state means the production image has no `tests/`, but the
   dev image has `tests/` overlay-mounted on top of an empty location.
   That's fine in this case but is undocumented in the file.
3. More importantly: `make test-backend` runs `pytest` *in the running
   container*, which depends on the bind-mount being present. In demo
   mode (no override), `tests/` is missing AND `pytest` isn't
   installed (CR-01). In dev mode, `pytest` still isn't installed —
   only the source files appear via the mount.

Combined with CR-01, this creates a confusing matrix where tests are
discoverable in dev mode but not runnable.

**Fix:** Document the dual-state explicitly with a header comment in
each `.dockerignore`, e.g.:

```
# tests/ excluded from production image to keep runtime lean;
# the dev override (docker-compose.override.yml) bind-mounts ./tests
# into /app/tests, where `make test-backend` (run via uv run pytest)
# picks them up. In demo mode, /app/tests is absent — by design.
tests/
```

If the intent is to allow tests in the runtime image, drop `tests/`
from `.dockerignore` and add `COPY --chown=app:app tests /app/tests`
to the runtime Dockerfile. Either is fine; the current state is
inconsistent.

---

### WR-04: `parsed_data/` placed inside the "Env files" group in `.gitignore`, with no separator before the next stanza

**File:** `.gitignore:28-34`

**Issue:**

```
# Env files (NEVER commit; pre-commit also blocks)
.env
.env.local
.env.*.local
services/*/.env
services/*/.env.local
parsed_data/                # Phase 2 output of api_products_maslotom.py

# IDE / editor noise
```

`parsed_data/` is a Phase 2 build artefact; it has no relationship to
env files. Grouping it inside the "Env files" stanza will confuse
future readers and will make the `!.env.example` negation lines at
file end (51-53) appear to be allow-listing parsed_data too, which
they're not.

**Fix:** Move `parsed_data/` to a dedicated "Build artefacts" or
"Generated data" stanza:

```
# Env files (NEVER commit; pre-commit also blocks)
.env
.env.local
.env.*.local
services/*/.env
services/*/.env.local

# Build artefacts / generated data
parsed_data/                # Phase 2 output of api_products_maslotom.py
```

---

### WR-05: Frontend Dockerfile builder stage runs `npm ci` and `npm run build` as root with no `USER` directive — supply-chain risk surface

**Files:**
- `services/admin-frontend/Dockerfile:3-8`
- `services/user-frontend/Dockerfile:3-8`

**Issue:** The frontend builder stages are:

```dockerfile
FROM node:22-alpine AS builder
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . .
RUN npm run build
```

There is no `USER` directive, so `npm ci` runs every transitive package
script as **root** with full container filesystem access. Compare to
the Python services, which switch to a non-root user immediately after
`useradd` and run with reduced privileges.

For a build-only ephemeral container, the runtime risk is bounded
(nothing persists beyond the COPY-out into the nginx stage). But:

1. A malicious postinstall script in any transitive can read/exfiltrate
   the build cache or `package-lock.json`.
2. Phase 2+ may add server-side build steps (e.g., generating
   ChatKit-aware bundles) where the exposure window grows.
3. The Python services already follow the non-root pattern — the FE
   builders should too, for posture consistency.

**Fix:** Add a non-root user before `npm ci`:

```dockerfile
FROM node:22-alpine AS builder
RUN adduser -D -H build && mkdir -p /app && chown -R build:build /app
USER build
WORKDIR /app
COPY --chown=build:build package.json package-lock.json ./
RUN --mount=type=cache,target=/home/build/.npm,uid=1000,gid=1000 npm ci
COPY --chown=build:build . .
RUN npm run build
```

(The node:22-alpine image already ships a `node` user — use that
instead of creating a new `build` user; the snippet above is a sketch.)

The runtime nginx stage is fine because nginx already drops to the
non-root `nginx` user for worker processes.

---

### WR-06: Backend `pyproject.toml` mypy config is `strict = true` but the only stub file (`app/main.py`) returns a `dict[str, bool]` without a `TypedDict` — mypy strict will flag any future typed-state code

**File:** `services/backend/pyproject.toml:41-44`

**Issue:** The mypy block:

```toml
[tool.mypy]
python_version = "3.13"
strict = true
files = ["app"]
```

…is well-intentioned, but `strict` enables `disallow_untyped_calls`,
`disallow_untyped_defs`, etc. Today's `app/main.py` passes because the
single function is fully annotated. As Phase 3+ adds modules, this
strictness compounds with two real risks:

1. The `make lint-backend` target tries to run `uv run mypy app`
   inside a container that doesn't have mypy installed (CR-01) — so
   strict mode is academic until CR-01 is fixed.
2. Once CR-01 is fixed and Phase 3 lands, `strict = true` will require
   every dependency that lacks bundled stubs to either ship stubs,
   have a `[[tool.mypy.overrides]]` block, or be added to
   `mypy --install-types`. There is no override section pre-staged.

This is a Warning, not a Blocker, because Phase 1's surface conforms.
But the lockstep with CR-01 makes the strictness untestable today.

**Fix:** Either (a) add a placeholder
`[[tool.mypy.overrides]]` stanza for known-no-stubs dependencies the
Phase 3 plan will introduce (`fastapi.testclient`, `pytest`, etc. —
they actually have stubs, so a list isn't required, but planning
where future overrides will live is helpful), or (b) keep the
strictness and ensure CR-01 is resolved before merging. Option (b)
is the right move; just call this out in the phase summary as a
known coupling.

---

### WR-07: Pre-commit ESLint hook depends on running containers, fail mode is opaque

**File:** `.pre-commit-config.yaml:55-70`

**Issue:** The local ESLint hooks shell out:

```yaml
entry: bash -c 'docker compose exec -T user-frontend npm run lint'
```

The inline comment acknowledges:

> NOTE: requires `make dev` (or `make up`) to have started the containers;
> otherwise this hook errors loudly.

"errors loudly" understates the failure mode:
- If the container is **not running**, `docker compose exec` returns
  exit code 1 with `service "user-frontend" is not running`. The
  pre-commit error chain hides this behind "hook failed" — the
  developer sees ESLint output errors despite ESLint never having run.
- If the developer is on a fresh checkout (`git clone && pre-commit run`),
  the hook fails before any lint signal is ever emitted.
- The `pass_filenames: false` directive means staged TS/TSX files are
  never passed to the hook — ESLint runs on **all** of `src/**` every
  time, which is slow and prevents per-file caching.

This is a Warning rather than Blocker because the documented entry
point (`pre-commit install` after `make demo`/`make dev`) works, but
the failure mode is brittle for forks. The PLAN file's design choice
to keep ESLint config inside the container is defensible (Pitfall —
duplicate config defeats per-service self-containment), but the hook
should at minimum guard against the "container not running" case.

**Fix:** Wrap the entry with a precondition check:

```yaml
entry: bash -c '
  if ! docker compose ps -q user-frontend 2>/dev/null | grep -q .; then
    echo "[pre-commit] user-frontend container is not running."
    echo "[pre-commit] Run: make dev   (or make up)   then retry the commit."
    exit 1
  fi
  docker compose exec -T user-frontend npm run lint
'
```

That isolates "container missing" from "lint failed" and gives the
developer a usable next step.

---

### WR-08: `docker-compose.yml` lacks a `networks:` declaration and any network-segmentation between admin and user frontends

**File:** `docker-compose.yml` (no networks block)

**Issue:** Without an explicit `networks:` block, Compose creates the
default bridge network and every service shares it. That's the v1
expected posture (same as the README), but two consequences:

1. The user-frontend container can `curl http://crm:8000/health` and
   reach the dummy CRM directly, bypassing the backend's intended
   facade. This is harmless in v1 because the CRM is also dummy data,
   but it sets the wrong precedent for forks layering authentication.
2. The admin-frontend can reach the user-frontend's nginx and vice
   versa, with no segmentation.

For a scaffold that will be forked into commercial engagements
(per CLAUDE.md), the network topology is part of the "stack shape"
the scaffold demonstrates. Forking from a flat network to a
segmented one mid-engagement is friction.

**Fix:** Define explicit networks even in v1, even if both currently
include all services:

```yaml
networks:
  app:           # all services
  data:          # postgres + redis + backend + crm only

services:
  postgres:
    networks: [data]
  redis:
    networks: [data]
  backend:
    networks: [app, data]
  crm:
    networks: [app, data]
  user-frontend:
    networks: [app]
  admin-frontend:
    networks: [app]
```

This costs nothing in v1, mechanically prevents user-frontend from
reaching postgres directly, and gives forks a defensible starting
shape.

---

### WR-09: `docker-compose.yml` health probes use simple string commands; backend + crm health endpoints expose `{"ok": true}` without a `503` path even on degraded state

**Files:**
- `docker-compose.yml:19-25, 30-34`
- `services/backend/app/main.py:14-17`
- `services/crm/app/main.py:16-18`

**Issue:** The Postgres + Redis healthchecks are correct
(`pg_isready` / `redis-cli ping`). But the **backend and crm
healthchecks** are baked into the Dockerfile (line 27 backend, 26 crm)
and run a Python urllib.request against `/health`. The `/health`
handler unconditionally returns `{"ok": True}` — there is no
"unhealthy" path. As a result:

1. If asyncpg loses its DB connection (Phase 3+), `/health` still
   returns 200 and the container reports `healthy`.
2. The healthcheck cannot distinguish "FastAPI worker accepts
   connections" from "the application is functional".

This is acceptable for Phase 1 because there is no DB connection yet.
But the `/health` contract is a load-bearing primitive that downstream
phases will read; locking it as "always ok" sets a poor pattern.

**Fix:** Stage two endpoints from day one, even if the second is a
stub:

```python
@app.get("/health")            # liveness — process up
def health() -> dict[str, bool]:
    return {"ok": True}

@app.get("/ready")             # readiness — dependencies reachable
def ready() -> dict[str, bool]:
    # Phase 3+: probe Postgres + Redis here
    return {"ok": True}
```

Then Dockerfile HEALTHCHECK should target `/ready`, not `/health`.
Compose can probe `/health`. Document the split in
`services/backend/README.md`.

## Info

### IN-01: Both Vite configs have `strictPort: true` only on `server`, not `preview` — preview falls back silently

**Files:**
- `services/admin-frontend/vite.config.ts:10-14`
- `services/user-frontend/vite.config.ts:10-14`

**Issue:** `server.strictPort: true` but `preview` block has no
`strictPort`. If preview's port is taken (e.g., during local
QA), Vite silently picks the next free port. Combined with CR-02,
the admin's preview also falls back through 5173 (already taken by
user-frontend) before landing on something else.

**Fix:** Add `strictPort: true` to both `preview` blocks (matching
`server` semantics) once CR-02 is resolved.

---

### IN-02: `infra/.gitkeep` is non-empty (a comment file) — convention drift

**File:** `infra/.gitkeep`

**Issue:** `.gitkeep` files are conventionally empty (zero bytes); they
exist solely to track an empty directory. `infra/.gitkeep` is a
1-line comment file. By contrast, `scripts/.gitkeep` is correctly
empty. The two should be consistent.

**Fix:** Either rename `infra/.gitkeep` to `infra/README.md` (since
it's documentation), or move the comment into a `# Phase 8 …`
sentinel committed alongside an actual placeholder file
(`infra/PHASE8_NOTES.md`), and replace `infra/.gitkeep` with an
empty file matching `scripts/.gitkeep`.

---

### IN-03: `.editorconfig` has `[*.{py}]` brace expansion with a single member — redundant

**File:** `.editorconfig:12`

**Issue:** `[*.{py}]` is equivalent to `[*.py]` and the brace expansion
is confusing. EditorConfig brace expansion is for multi-member sets
(e.g., `[*.{ts,tsx}]`).

**Fix:** Drop the braces:

```ini
[*.py]
indent_size = 4
```

---

### IN-04: `services/admin-frontend/src/index.css` has a stale comment about `@theme` blocks but no actual content

**File:** `services/admin-frontend/src/index.css:2`

**Issue:** Line 2 reads:

```css
/* v4 prefers @theme blocks for design tokens; default theme is fine for the Phase 1 stub. */
```

The comment is a useful hint, but the corresponding `@theme { … }`
block is absent. In Tailwind v4, `@theme` is the new mechanism for
design tokens (replacing v3's `tailwind.config.js`), so when Phase 7
adds tokens, where do they go?

**Fix:** Either drop the comment until Phase 7, or seed an empty
`@theme` block as a placeholder:

```css
@import 'tailwindcss';

@theme {
  /* Phase 7 (AFE-*) seeds design tokens here; defaults are fine for the Phase 1 stub. */
}
```

---

### IN-05: `tests/foundation/test_demo_health.sh` does not verify the `/health` HTTP responses, only Docker healthcheck status

**File:** `tests/foundation/test_demo_health.sh:24-26`

**Issue:** The test reads `State.Health.Status` from `docker inspect`,
but a container can be `healthy` per its own HEALTHCHECK while still
returning a non-`{"ok": true}` body (or wrong status code) to a real
HTTP client. The Phase 1 contract is that `/health` returns
`{"ok": true}` — but the smoke test doesn't actually probe that.

**Fix:** After the inspect-based gate passes, add a small block:

```bash
for url in http://localhost:8000/health http://localhost:8001/health; do
  resp=$(curl -fsS "$url" || echo FAIL)
  if [[ "$resp" != '{"ok":true}' ]]; then
    echo "FAIL: $url returned: $resp"
    exit 1
  fi
done
```

---

### IN-06: `docker-compose.override.yml:32, 46` use `npm install` (not `npm ci`) inside dev containers — non-deterministic dev installs

**File:** `docker-compose.override.yml:32, 46`

**Issue:** The dev override runs `npm install && npm run dev …`. The
production Dockerfile uses `npm ci`, which is reproducible from
`package-lock.json`. `npm install` may write to `package-lock.json`
and silently drift if a transitive dep advertises a new compatible
version. Combined with the anonymous `node_modules` volume that
preserves the install across container restarts, drift is invisible.

**Fix:** Use `npm ci`:

```yaml
command: ["sh", "-c", "npm ci && npm run dev -- --host 0.0.0.0 --port 5173"]
```

`npm ci` requires `package-lock.json` to be present, which the bind
mount guarantees.

---

### IN-07: Dev override anonymous `node_modules` volumes are unnamed — debugging tooling cannot inspect them

**File:** `docker-compose.override.yml:30, 44`

**Issue:** `- /app/node_modules` declares an anonymous volume. The
in-line comment correctly explains why (preserves container's
node_modules from being shadowed by the host bind mount), but
anonymous volumes don't survive `make clean` cleanly — `docker compose
down -v` removes them, but `docker volume prune` after a partial
crash may strand them.

**Fix:** Use a named volume per service:

```yaml
volumes:
  - ./services/user-frontend:/app
  - user_frontend_node_modules:/app/node_modules

# bottom of file:
volumes:
  user_frontend_node_modules:
  admin_frontend_node_modules:
```

---

_Reviewed: 2026-05-02T10:37:57Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_

## Fixes Applied

**Applied at:** 2026-05-02
**Applied by:** Claude (gsd-code-fixer), invoked from `/gsd-code-review-fix all` workflow.
**Scope:** ALL findings (4 critical + 9 warning + 7 info = 20 findings).
**Commit format:** `fix(01): {description} ({finding-id})`.

All 20 findings were fixed and committed atomically. Each commit listed below
extends `master` from `86be05e` (Phase 1 sealed). No findings were skipped.

### Critical (4/4 fixed)

| ID    | Commit    | Summary |
|-------|-----------|---------|
| CR-01 | `980f9f8` | Install `uv` binary in runtime stage of `services/{backend,crm}/Dockerfile`; copy `pyproject.toml` + `uv.lock` into runtime image; update dev override to `uv sync --frozen --extra dev && uv run uvicorn …` so `pytest`, `ruff`, `mypy`, `httpx` are reachable for `make {lint,test,fmt}-{backend,crm}`. Resolves DEF-01-01. |
| CR-02 | `b84f918` | Set admin-frontend `vite.config.ts` `server.port` and `preview.port` to `5174`; mirror `strictPort: true` to preview block. Drop redundant `--port` flags from `docker-compose.override.yml` for both frontends so the configs drive ports authoritatively. |
| CR-03 | `73160f2` | Add `"@eslint/js": "^9.0.0"` to `services/admin-frontend/package.json` `devDependencies`, mirroring user-frontend declaration. Removes reliance on transitive resolution. |
| CR-04 | `88c60fa` | Add `.gitleaks.toml` at repo root with `[extend] useDefault = true` and an allowlist anchored to both the fixture path (`tests/foundation/test_precommit_secret\.sh`) AND the literal fake-key regex. Real leaks elsewhere remain detectable. |

### Warning (9/9 fixed)

| ID    | Commit    | Summary |
|-------|-----------|---------|
| WR-01 | `ddeb9df` | Replace flat 60s sleep in `tests/foundation/test_demo_health.sh` with bounded polling loop (`TIMEOUT=120`, `INTERVAL=3`, env-overridable). Per-container health dump on failure. |
| WR-02 | `1722231` | Add `dev-backend`, `dev-crm`, `dev-user-frontend`, `dev-admin-frontend` Make targets referenced by per-service READMEs and `FORK_CHECKLIST.md`. Auto-discoverable via `make help`. |
| WR-03 | `49c81ce` | Add header comment to `services/{backend,crm}/.dockerignore` documenting the demo-vs-dev `tests/` dual-state (excluded from production image; bind-mounted at runtime in dev). |
| WR-04 | `551adb8` | Move `parsed_data/` out of "Env files" group in `.gitignore` into its own "Build artefacts / generated data" stanza. |
| WR-05 | `790c8fc` | Drop to non-root `node` user (uid=1000, ships with `node:22-alpine`) before `npm ci` in `services/{user,admin}-frontend/Dockerfile` builder stages. Mount npm cache at `/home/node/.npm` with matching uid/gid; `COPY --chown=node:node` for source. |
| WR-06 | `be3b475` | Pre-stage empty `[[tool.mypy.overrides]]` template comment in `services/{backend,crm}/pyproject.toml`; document the now-resolved CR-01 lockstep. |
| WR-07 | `8542f16` | Wrap pre-commit ESLint hook entries in a precondition check (`docker compose ps -q <svc>`) that prints "Run: make dev" guidance on miss. Per-service self-containment preserved. |
| WR-08 | `d39cb72` | Add explicit `app` + `data` networks to `docker-compose.yml`. Frontends live ONLY on `app`, postgres + redis live ONLY on `data`, backend + crm bridge both. Mechanically prevents user-frontend from reaching postgres directly. |
| WR-09 | `4ae0564` | Stage `/health` (liveness) + `/ready` (readiness) split in both `services/{backend,crm}/app/main.py`. Dockerfile HEALTHCHECK still targets `/health` in Phase 1; downstream phases switch to `/ready` once it has real probes. |

### Info (7/7 fixed)

| ID    | Commit    | Summary |
|-------|-----------|---------|
| IN-01 | `545c5d4` (user-frontend) + `b84f918` (admin via CR-02) | Add `strictPort: true` to `preview` block in both Vite configs to mirror `server` semantics. |
| IN-02 | `9bfbf2b` | Move Phase-8 forward-pointer prose from `infra/.gitkeep` (1-line comment file → convention drift) into a proper `infra/README.md`; truncate `infra/.gitkeep` to 0 bytes matching `scripts/.gitkeep`. |
| IN-03 | `427c025` | Drop redundant single-member brace expansion in `.editorconfig` (`[*.{py}]` → `[*.py]`). |
| IN-04 | `cd1b9f4` | Replace stale `@theme` comment in `services/admin-frontend/src/index.css` with empty `@theme {}` block placeholder, pre-staging Phase 7 design-token home. |
| IN-05 | `1ffaf1a` | Add `/health` HTTP contract verification (curl `http://localhost:{8000,8001}/health`) to `tests/foundation/test_demo_health.sh` after the docker-health gate. |
| IN-06 | `323ac2e` | Switch dev-override frontend commands from `npm install` → `npm ci` for deterministic, lockfile-driven installs. |
| IN-07 | `ac2360b` | Name the dev-override `node_modules` volumes (`user_frontend_node_modules`, `admin_frontend_node_modules`); declare them in a top-level `volumes:` block. |

### Notes

- **No regressions of Plan 11's 16/16 acceptance criteria expected.** The only behavior changes that could affect existing acceptance are: WR-01 (`test_demo_health.sh` polling) — strictly relaxes the timing budget; WR-09 (added `/ready` endpoint) — additive, does not affect `/health` contract; WR-08 (network segmentation) — frontends never reached postgres/redis directly anyway.
- **CR-01 fix unblocks `make dev`, `make lint-{backend,crm}`, `make test-{backend,crm}`, `make fmt-{backend,crm}` end-to-end** — DEF-01-01 in `deferred-items.md` is now resolvable in Phase 1 rather than Phase 8.
- **No new files were created beyond fix scope:** `.gitleaks.toml` (required by CR-04) and `infra/README.md` (companion to IN-02 truncation of `infra/.gitkeep`). No scaffolding, no refactors.
- **No findings were skipped.** Every CR/WR/IN id from the report has an atomic `fix(01): … ({id})` commit on master.

_Fixes applied: 2026-05-02_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 1_

