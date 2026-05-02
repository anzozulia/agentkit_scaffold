# Phase 1 — Deferred Items

> Issues surfaced by Plan 11 acceptance battery that are NOT blocking Phase 1
> sign-off (Phase 1 must-haves all green) but should be addressed in a follow-up
> plan or absorbed into Phase 8's docker-hardening scope (POL-04 / DEPL-04).
>
> Created by Plan 11 per the executor scope-boundary rule:
> "Only auto-fix issues DIRECTLY caused by the current task's changes. Pre-existing
> warnings, linting errors, or failures in unrelated files are out of scope."

---

## DEF-01-01 — `make dev` is broken (override expects `uv` in runtime image)

**Discovered by:** Plan 11 Phase D (running `make dev` to verify ESLint container hooks)

**Symptom:**

```
$ make dev
...
exec: "uv": executable file not found in $PATH: unknown
make: *** [dev] Error 1
```

**Root cause:**

`docker-compose.override.yml` overrides backend + crm `command:` to `uv run uvicorn ...`
(see lines 13, 21 of `docker-compose.override.yml`). The runtime stage of
`services/{backend,crm}/Dockerfile` ships `/app/.venv/bin/uvicorn` on PATH but
does NOT copy the `uv` binary out of the builder stage. Therefore the dev
override cannot start its containers — `uv` is missing.

This was a Plan 09 design oversight: the override assumed `uv` would be present
in runtime, but Plan 05/06's slim Dockerfile (D-04 invariant: <250MB) deliberately
excluded `uv` to keep the image slim.

**Why deferred (not blocking Phase 1):**

- Plan 11's MUST-HAVE list is centred on `make demo` as the integration anchor.
  `make demo` works correctly (6/6 healthy containers, all health probes green).
- D-05 verification command (`grep -q "command:.*--reload" <(docker compose config)`)
  passes — the override IS correctly merged; the issue is runtime, not config-merge.
- ESLint container hooks (which require `make dev` to be up) are an infrastructure
  design choice acknowledged in `.pre-commit-config.yaml` line 55: "requires
  `make dev` (or `make up`) to have started the containers; otherwise this hook
  errors loudly". Plan 11 verified host-side ESLint passes; container hook
  itself fires correctly (we saw it fail loudly on missing service in Plan 11
  Phase C).
- Phase 8 (DEPL-04: "Local-dev workflow has its own Make target with hot reload
  across services") is the natural home for this fix.

**Recommended fix (for follow-up):**

Two viable options:

- **Option A (preferred — keep production-shape lean):** Add a `dev` build
  target to `services/{backend,crm}/Dockerfile` that COPIES uv into the runtime
  layer. Override `target: dev` in `docker-compose.override.yml` so `make dev`
  builds the dev-shape image while `make demo` builds the runtime-shape one.
- **Option B (simpler but bloats image):** Always copy `/usr/local/bin/uv`
  from builder to runtime in the Python Dockerfiles. ~20MB bloat per image
  (roughly 52MB → 72MB), still under the 250MB D-04 ceiling but loses the
  cleanliness gain.

**Disposition:** Defer to Phase 8 (DEPL-04 / POL-04 demo-hardening) or a
dedicated Phase 1.5 patch plan if the team wants `make dev` working before
Phase 2 begins.

**Tracking ID:** DEF-01-01

---

## DEF-01-02 — Stopping host Postgres/Redis to free ports is documentation-worthy

**Discovered by:** Plan 11 Phase D (initial `make demo` failed with port conflict)

**Symptom:**

```
Error response from daemon: failed to set up container networking: driver failed
programming external connectivity on endpoint ...-backend-1: Bind for 0.0.0.0:8000
failed: port is already allocated
```

**Root cause:**

Developers with Homebrew `postgresql@*` or `redis` services running locally on
:5432 / :6379 (a common state for Mac developers) will hit a port conflict when
running `make demo`. Other unrelated containers also using :8000 / :8001 will
collide.

**Why deferred:**

- Not a Phase 1 deliverable bug; an environment-hygiene concern.
- Could be handled in `README.md` quick-start ("Stop any host postgres/redis
  before `make demo`") OR by changing compose port bindings to less-common
  externals (e.g., `15432:5432` for postgres). Option B is heavier-touch and
  changes published-port semantics for Phase 4+ FE consumers.

**Recommended fix:**

Add a Note section to `README.md` (or `docs/troubleshooting.md` — new file
for Phase 8) listing the standard port-conflict resolution:

```bash
brew services stop postgresql@14 redis 2>/dev/null
docker stop $(docker ps -aq --filter publish=8000 --filter publish=8001) 2>/dev/null
```

**Disposition:** Defer to Phase 8 (POL-04 demo-hardening) or absorb into
README.md as a documentation-only patch.

**Tracking ID:** DEF-01-02

---

## DEF-01-03 — In-container pytest does not work in demo mode (uv missing in runtime)

**Discovered by:** Plan 11 Phase D (`docker compose exec -T backend uv run pytest tests/test_health.py`)

**Symptom:**

```
OCI runtime exec failed: exec failed: unable to start container process:
exec: "uv": executable file not found in $PATH: unknown
```

**Root cause:**

Same as DEF-01-01 — runtime image has `.venv/bin` on PATH but no `uv` binary.
Additionally, `tests/` is NOT copied into the runtime image (Dockerfile only
copies `app/`). So in-container pytest in demo mode is impossible by design.

**Why deferred:**

- Phase 1 VALIDATION.md explicitly maps the FOUND-08 health-stub rows to
  HOST-side pytest: `cd services/backend && uv run pytest tests/test_health.py`,
  not `docker compose exec`. Plan 11's Phase D mistakenly expanded scope.
- Host-side pytest works (verified in this run after `uv sync --extra dev`).
- The architectural intent is: in-container pytest belongs in DEV mode (with
  bind mounts + dev deps), not DEMO mode. Same fix as DEF-01-01.

**Recommended fix:**

Same as DEF-01-01 — add a dev-target Dockerfile stage that ships `uv` + bind-mounts
the `tests/` directory.

**Disposition:** Resolved alongside DEF-01-01. No standalone work item.

**Tracking ID:** DEF-01-03 (subordinate to DEF-01-01)

---

## DEF-01-04 — Pre-commit hook environment install requires SSL_CERT_FILE on macOS Python 3.13

**Discovered by:** Plan 11 Phase B (cold pre-commit run)

**Symptom:**

```
URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify
failed: unable to get local issuer certificate (_ssl.c:1032)>
```

**Root cause:**

macOS-installed Python 3.13 doesn't bundle a CA cert chain by default; pre-commit's
golang-language hook (used to install gitleaks) calls `urllib.request.urlopen`
with no fallback. The standard fix is to set `SSL_CERT_FILE=/etc/ssl/cert.pem`
or install `certifi`.

**Why deferred:**

- Not a code defect — environment configuration.
- README.md quick-start should mention this for first-time pre-commit installers
  on macOS Python 3.13. Currently it doesn't.

**Recommended fix:**

Add to `README.md` quick-start section (or `docs/troubleshooting.md`):

```bash
# macOS Python 3.13: pre-commit's gitleaks installer needs CA bundle
export SSL_CERT_FILE=/etc/ssl/cert.pem
pre-commit install
```

**Disposition:** Defer to Phase 8 (POL-04 demo-hardening) or absorb into
README.md as a documentation patch.

**Tracking ID:** DEF-01-04
