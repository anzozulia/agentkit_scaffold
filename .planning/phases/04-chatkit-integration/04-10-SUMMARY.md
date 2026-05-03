---
phase: 04-chatkit-integration
plan: 10
subsystem: chatkit-infrastructure

tags: [chatkit, docker-compose, named-volume, env-config, attachments, cors, d-05, d-07, d-08, d-10, d-15, d-19, chat-05-volume-backed, wave-3]

# Dependency graph
requires:
  - phase: 01-foundation-build-harness
    provides: docker-compose.yml + docker-compose.override.yml shape (D-05); .env.example single-source-of-truth pattern with [Phase N] group tags (FOUND-04, Pitfall #21); IN-07 calcified pattern — named volumes (not anonymous) so `docker volume ls` finds them and `make clean` removes via `docker compose down -v`; services/backend/Dockerfile non-root `app:app` user (uid 999) with `USER app` directive
  - phase: 02-crm-foundations
    provides: services/crm/Dockerfile precedent — `RUN mkdir -p /app/runtime_images && chown app:app /app/runtime_images` mount-point pre-creation (Phase 2 D-13 runtime-volume pattern); the Phase 4 attachment-byte volume mirrors this shape
  - phase: 04-chatkit-integration
    provides: plan 04-02 settings.frontend_origins / user_session_secret / user_session_ttl_seconds / max_attachment_bytes / echo_stub_model fields + _DEV_DEFAULTS["user_session_secret"] = "user-session-secret-change-me" (D-07 lockstep); plan 04-06 AttachmentStoreImpl ATTACHMENT_DIR = Path("/app/runtime_attachments") module constant; plan 04-08 chatkit router; plan 04-09 main.py wiring + AgentKitServer construction in lifespan
provides:
  - docker-compose.yml — backend service spec gains `volumes:` block with `- backend_attachments:/app/runtime_attachments` (Phase 4 D-05 named volume mount target); top-level `volumes:` block declares `backend_attachments:` alongside existing `pg_data:`
  - docker-compose.override.yml — backend volumes list gains `- backend_attachments:/app/runtime_attachments` so the dev profile (`make dev`) ALSO mounts the volume alongside the 4 existing bind mounts (app, tests, pyproject.toml, uv.lock)
  - .env.example — new `[Phase 4] ChatKit — user-session cookie + CORS + attachments` block with 5 env vars (USER_SESSION_SECRET, USER_SESSION_TTL_SECONDS, FRONTEND_ORIGINS, MAX_ATTACHMENT_BYTES, ECHO_STUB_MODEL); existing `[Phase 4] ChatKit — domain key + OpenAI auth` block (OPENAI_API_KEY + CHATKIT_DOMAIN_KEY) byte-for-byte unchanged
  - services/backend/Dockerfile — adds `RUN mkdir -p /app/runtime_attachments && chown app:app /app/runtime_attachments` BEFORE the `USER app` directive so the named volume mounted at /app/runtime_attachments inherits app:app ownership at first creation (mirrors Phase 2 CRM Dockerfile precedent — REQUIRED for AttachmentStoreImpl.write_file to succeed at runtime)
  - End-to-end attachment-byte path now usable in BOTH `make dev` and `make demo`: `docker compose up -d backend` makes the container have a writable `/app/runtime_attachments` directory owned by `app:app` (uid 999) at runtime; `docker compose down -v` removes the volume cleanly per FORK_CHECKLIST §3
affects: [04-11, 05]

# Tech tracking
tech-stack:
  added: []  # No new libraries — pure infra YAML + .env edits
  patterns:
    - "Named-volume mount-point pre-creation pattern: when a Docker named volume is mounted into an image, the mount point's UID/GID is inherited from the underlying image directory at first volume creation. If the dir doesn't exist in the image, Docker creates it owned by root:root — and a non-root container user (Phase 1 D-04 baseline: app:app, uid 999) cannot write to it. The fix is the Phase 2 CRM Dockerfile precedent: `RUN mkdir -p /app/runtime_attachments && chown app:app /app/runtime_attachments` BEFORE `USER app`. Phase 4 elaborates on Phase 2 because attachments are user-uploaded (need a true top-level named volume + cross-`make clean` persistence) vs CRM's baked-in seed images (Dockerfile-level dir; ephemeral)."
    - "Two `[Phase 4]` group-tag blocks pattern in .env.example: the existing block (OPENAI_API_KEY + CHATKIT_DOMAIN_KEY) was created by plan 04-01 as forward-declared in Phase 1; this plan adds a SECOND `[Phase 4]` block with the user-session + CORS + attachments vars. Two blocks under the same group tag is valid — Phase 1's pattern doesn't say one block per phase, just `[Phase N]` group tags as separators between unrelated env-var groups. Future phases can split further if a phase has 3+ unrelated concerns."
    - "Compose volumes-list MERGE semantics: when `docker compose up` runs without `-f`, it auto-merges docker-compose.yml + docker-compose.override.yml. The `services.backend.volumes` lists are NOT replaced — they're concatenated, with deduplication on identical entries. So having `- backend_attachments:/app/runtime_attachments` in BOTH the base AND the override is safe (Compose deduplicates) but redundant; the plan keeps it in both because `make demo` uses `-f docker-compose.yml` (skipping override) and the named volume must be mounted in that path too."
    - "Plan 04-02 deviation reconciliation: plan 04-02 added USER_SESSION_SECRET=user-session-secret-change-me to the existing [Phase 4] block as a Rule-3 emergency fix (Settings module loads at import time and would crash without it). This plan moves that line OUT of the original block and INTO the new [Phase 4] block where it belongs per the Phase 4 plan structure. Net effect: same single occurrence in .env.example (verify gate count==1 satisfied), better organization."

key-files:
  created:
    - .planning/phases/04-chatkit-integration/04-10-SUMMARY.md (this file)
  modified:
    - docker-compose.yml (+3 lines: backend.volumes block + 1 entry; top-level backend_attachments declaration)
    - docker-compose.override.yml (+1 line: backend_attachments entry appended to backend.volumes)
    - .env.example (+11 lines, -1 line: new [Phase 4] group block with 5 vars; the existing USER_SESSION_SECRET line moved into the new block)
    - services/backend/Dockerfile (+6 lines: mkdir + chown app:app for /app/runtime_attachments before USER app — Rule 2 deviation; required for the named volume to be writable by the container's runtime user)

key-decisions:
  - "Moved the existing USER_SESSION_SECRET line (added by plan 04-02 as a Rule-3 emergency fix) OUT of the original [Phase 4] block (OPENAI_API_KEY + CHATKIT_DOMAIN_KEY) and INTO the new [Phase 4] block (this plan's user-session + CORS + attachments group). Rationale: the plan 04-02 fix correctly added the env var to .env.example to prevent Settings module load-time crashes, but it left the var in the wrong block. This plan reconciles by moving it; the verify gate `grep -c '^USER_SESSION_SECRET=user-session-secret-change-me' | grep -q '^1$'` requires EXACTLY ONE occurrence (no duplication), so re-adding to the new block while keeping the old line would have failed the gate. The D-07 lockstep is preserved (the string `user-session-secret-change-me` is byte-identical to _DEV_DEFAULTS['user_session_secret'] in services/backend/app/settings.py)."
  - "Added `RUN mkdir -p /app/runtime_attachments && chown app:app /app/runtime_attachments` to services/backend/Dockerfile as a Rule 2 (auto-add missing critical functionality) deviation. The plan's <action> blocks (3 tasks) only edit docker-compose.yml + docker-compose.override.yml + .env.example — but the plan's <verification> block §6 explicitly requires `docker compose up -d backend && docker compose exec -T backend ls -la /app/runtime_attachments` to succeed (the directory MUST exist and be writable by the container's runtime user). Without the Dockerfile mkdir+chown, Docker creates the volume mount point owned by root:root on first volume creation; the container's `app:app` user (uid 999, set by Phase 1 D-04 baseline `USER app` directive) gets PermissionError on write. This is correctness-first scope: the named volume mount alone is necessary but not sufficient — the mount point's ownership must also be set in the image. Mirrors the Phase 2 services/crm/Dockerfile precedent that this plan's <read_first> for Task 1 explicitly cites: `RUN mkdir -p /app/runtime_images && chown app:app /app/runtime_images`."
  - "Kept the named-volume entry in BOTH docker-compose.yml AND docker-compose.override.yml even though Compose's auto-merge would deduplicate identical entries. Rationale: `make demo` uses `docker compose -f docker-compose.yml up` which SKIPS the override file (Pitfall D-style explicit `-f` bypasses auto-merge). If the named-volume entry were ONLY in the override, `make demo` would have a backend without the attachments volume — and prod-shaped builds would silently lose attachment persistence. Keeping the entry in the BASE makes both code paths land at the same `/app/runtime_attachments` directory backed by the same named volume; the override entry is redundant under `make dev` but makes the dev volumes-list explicit at a glance for future readers."

patterns-established:
  - "Phase 4 attachments infrastructure pattern: 4 calcified locations must stay lockstepped — (1) docker-compose.yml backend.volumes (named-volume mount), (2) docker-compose.yml top-level volumes: declaration, (3) docker-compose.override.yml backend.volumes (dev overlay mount, redundant but explicit), (4) services/backend/Dockerfile mkdir + chown (mount-point ownership). The fork-forward shape: a commercial fork that wants a different storage backend (e.g., S3 instead of local volume) replaces the AttachmentStoreImpl write_file/read_file body but leaves the 4 infra locations untouched (no-op) OR removes the 4 locations + the `/app/runtime_attachments` Dockerfile mkdir if S3-only. FORK_CHECKLIST §3 flags this."
  - "D-07 lockstep verification idiom: `diff <(grep '^USER_SESSION_SECRET=' .env.example | cut -d= -f2- | awk -F'#' '{print $1}' | sed 's/[[:space:]]*$//') <(grep '\"user_session_secret\":' services/backend/app/settings.py | grep -oE '\"[^\"]+\"' | tail -1 | tr -d '\"')` produces empty output if the .env.example placeholder string == _DEV_DEFAULTS['user_session_secret']. Reusable for any future env-var that joins _DEV_DEFAULTS — the strings MUST match verbatim or the prod-gate validator's exact-match check throws a false-positive (or false-negative)."
  - "Named-volume Recreation lifecycle: `docker compose up -d backend` on an EXISTING running container does NOT apply new volume mounts (Compose only recreates the container if the spec hash changed in a Compose-significant way; volume additions don't always trigger this). The fix is `docker compose up -d backend` with the new spec, which DOES trigger recreation; or `docker compose down backend && docker compose up -d backend` for explicit lifecycle. The Dockerfile fix in this plan also requires `docker compose build backend` because the image content changed."

requirements-completed: [CHAT-05]
# CHAT-05 (attachment validation pipeline) was already marked complete by plan 04-06 in REQUIREMENTS.md (the AttachmentStoreImpl write_file/read_file body + 8-test suite). This plan closes the LAST infrastructure piece — the named volume backing the `/app/runtime_attachments/` directory — so end-to-end byte persistence works in both `make dev` and `make demo`. Plan 04-08 already wired the upload + download endpoints; without this plan's volume mount the endpoints would fail with PermissionError at runtime. The CHAT-05 checkbox in REQUIREMENTS.md stays checked (this plan reinforces it but does not toggle the box; the plan-frontmatter `requirements: [CHAT-05]` is for traceability only).

# Metrics
duration: 4min
completed: 2026-05-03
---

# Phase 4 Plan 10: ChatKit Attachments Volume + Phase 4 .env.example Activation Summary

**Landed the infrastructure side of Phase 4 attachments + user-session config: the `backend_attachments` named Docker volume mounted at `/app/runtime_attachments` on the backend service spec (BOTH `docker-compose.yml` for `make demo` and `docker-compose.override.yml` for `make dev`); the top-level `volumes:` declaration alongside `pg_data:`; the `[Phase 4] ChatKit — user-session cookie + CORS + attachments` block in `.env.example` with 5 env vars (USER_SESSION_SECRET, USER_SESSION_TTL_SECONDS, FRONTEND_ORIGINS, MAX_ATTACHMENT_BYTES, ECHO_STUB_MODEL); plus a Rule 2 auto-fix to `services/backend/Dockerfile` adding `RUN mkdir -p /app/runtime_attachments && chown app:app /app/runtime_attachments` before `USER app` so the named volume's mount-point inherits `app:app` (uid 999) ownership at first creation. Without the Dockerfile fix, the AttachmentStoreImpl.write_file would fail with PermissionError because Docker creates the volume mount point owned by root:root when no underlying image dir exists. After `docker compose build backend && docker compose up -d backend`, the `/app/runtime_attachments` directory exists, is owned by `app:app`, and is writable; backend test suite stays at `126 passed, 1 skipped` (no regressions). USER_SESSION_SECRET=user-session-secret-change-me matches `_DEV_DEFAULTS["user_session_secret"]` verbatim per D-07 lockstep — the existing plan 04-02 placement of this var in the original [Phase 4] block was moved into the new block to satisfy the verify-gate `count==1` constraint without duplication.**

## Performance

- **Duration:** ~4 min
- **Started:** 2026-05-03T21:22:20Z
- **Completed:** 2026-05-03T21:26:41Z
- **Tasks:** 3 of 3 (all `type="auto"`; pure infra YAML + .env + Dockerfile)
- **Files modified:** 4 (docker-compose.yml, docker-compose.override.yml, .env.example, services/backend/Dockerfile) + 1 created (this SUMMARY.md)

## Accomplishments

### Task 1 — `docker-compose.yml` (+3 lines)

- Added `volumes:` block to the `backend:` service spec (between `depends_on:` and `ports:` per Compose's idiomatic ordering — `volumes:` sits with the runtime spec) with the single entry `- backend_attachments:/app/runtime_attachments    # Phase 4 D-05 — user-uploaded attachment bytes (mirrors Phase 2 CRM /api/images/ runtime-volume pattern)`.
- Declared `backend_attachments:` in the top-level `volumes:` block alongside the existing `pg_data:`. The named volume must be at top-level so `docker compose down -v` removes it explicitly (Phase 1 IN-07 calcified pattern: "named (not anonymous) so `docker volume ls` / `docker volume inspect` can find it, and `make clean` removes it explicitly via `docker compose down -v`").
- Existing `pg_data:` declaration unchanged.
- Existing service blocks for postgres/redis/crm/user-frontend/admin-frontend unchanged.
- Existing networks block unchanged.

**Verification gates fired (Task 1):**
- `grep -c '^      - backend_attachments:/app/runtime_attachments' docker-compose.yml` returns `1` ✓
- `grep -c '^  backend_attachments:$' docker-compose.yml` returns `1` ✓
- `grep -c '^  pg_data:$' docker-compose.yml` returns `1` ✓
- `docker compose -f docker-compose.yml config` parses cleanly + reports both the volume mount under `services.backend.volumes` AND the top-level `backend_attachments:` declaration

### Task 2 — `docker-compose.override.yml` (+1 line)

- Appended `- backend_attachments:/app/runtime_attachments    # Phase 4 D-05 — named volume; persists between `make dev` runs and `make clean` removes via `docker compose down -v`` to the existing 4 bind mounts on `backend.volumes` (app, tests, pyproject.toml, uv.lock).
- Existing `command:` line for the backend (the `uv sync && uvicorn ... --reload` line) unchanged.
- Existing crm + user-frontend + admin-frontend overlay blocks unchanged.
- Existing top-level `volumes:` block (user_frontend_node_modules + admin_frontend_node_modules) unchanged — `backend_attachments` is declared in the BASE compose file, NOT redeclared here (Compose merges declarations across files).

**Verification gates fired (Task 2):**
- `grep -c '^      - backend_attachments:/app/runtime_attachments' docker-compose.override.yml` returns `1` ✓
- All 4 existing bind mounts (app, tests, pyproject.toml, uv.lock) still present (each grep returns `1`)
- `user_frontend_node_modules:` and `admin_frontend_node_modules:` declarations still present (each grep returns `2` — once in volumes-list reference, once in top-level declaration)
- `docker compose config` (auto-merge of base + override) parses cleanly + reports the merged backend.volumes list with 4 bind mounts + 1 named volume

### Task 3 — `.env.example` (+11 lines, -1 line) + `services/backend/Dockerfile` (+6 lines, Rule 2 deviation)

**.env.example changes:**

Inserted IMMEDIATELY AFTER the existing `CHATKIT_DOMAIN_KEY=domain_pk_local_dev` line (and BEFORE the Phase 8 GRAFANA_ADMIN_PASSWORD block) a new group:

```bash
# ----------------------------------------------------------------------------
# [Phase 4] ChatKit — user-session cookie + CORS + attachments (D-03/D-04/D-08/D-10).
# USER_SESSION_SECRET is gated in production via _DEV_DEFAULTS; the others have
# sensible non-secret defaults the planner trusts forks will inherit unless they
# need to override (FRONTEND_ORIGINS for prod URL, MAX_ATTACHMENT_BYTES for cap tuning).
# ----------------------------------------------------------------------------
USER_SESSION_SECRET=user-session-secret-change-me  # D-03; min 32 random bytes in prod (FORK_CHECKLIST §2)
USER_SESSION_TTL_SECONDS=3600                       # D-04; 1h sliding TTL window for the user-session cookie
FRONTEND_ORIGINS=http://localhost:5173              # D-10; CSV CORS allowlist; Phase 8 demo profile collapses to demo URL
MAX_ATTACHMENT_BYTES=26214400                       # D-08; 25MB hard cap; per-fork tunable
ECHO_STUB_MODEL=gpt-5.4-mini                        # D-09; Phase 4 echo stub model; Phase 5 deletes (admin DB-driven)
```

**Note on USER_SESSION_SECRET placement:** plan 04-02 added `USER_SESSION_SECRET=user-session-secret-change-me  # D-03 — separate from JWT_SECRET; rotated per FORK_CHECKLIST §2` to the EXISTING [Phase 4] block as a Rule-3 emergency fix (Settings module loads at import time; without the var, the running container would crash). This plan moves that line OUT of the original block (which now correctly contains only OPENAI_API_KEY + CHATKIT_DOMAIN_KEY) and INTO the new block, with an updated inline comment matching the new block's style (`D-03; min 32 random bytes in prod (FORK_CHECKLIST §2)`). Net effect: ONE occurrence of `USER_SESSION_SECRET=user-session-secret-change-me` in .env.example (verify gate `count==1` satisfied), better grouping by concern.

**services/backend/Dockerfile changes (Rule 2 deviation):**

Added 5 lines BEFORE the `USER app` directive:

```dockerfile
# Phase 4 D-05: pre-create the runtime_attachments mount-point with `app:app`
# ownership so the named volume mounted at /app/runtime_attachments inherits
# this ownership (Docker copies the underlying dir's ownership to the new
# volume on first creation). Mirrors Phase 2 services/crm/Dockerfile's
# `mkdir -p /app/runtime_images && chown app:app /app/runtime_images` precedent.
RUN mkdir -p /app/runtime_attachments && chown app:app /app/runtime_attachments
```

Without this, after a fresh `docker volume create agentkit_scaffold_tech_demo_backend_attachments` (which Compose does on first `up -d backend` after the volume mount lands), the mount point inside the container would be owned by `root:root` because Docker has no underlying image dir to take ownership from. The container's `app:app` user (uid 999, set by `USER app` directive at line 49 of the original Dockerfile) would get `PermissionError: [Errno 13] Permission denied: '/app/runtime_attachments/<id>.<ext>'` on the first `await asyncio.to_thread(path.write_bytes, data)` call inside `AttachmentStoreImpl.write_file` (plan 04-06). The Dockerfile mkdir+chown ensures the underlying image dir is `app:app`-owned BEFORE the named volume mounts on top, and Docker copies that ownership to the new volume.

**Verification gates fired (Task 3 + Dockerfile fix):**
- `grep -c '^USER_SESSION_SECRET=user-session-secret-change-me' .env.example` returns `1` ✓
- `grep -c '^USER_SESSION_TTL_SECONDS=3600' .env.example` returns `1` ✓
- `grep -c '^FRONTEND_ORIGINS=http://localhost:5173' .env.example` returns `1` ✓
- `grep -c '^MAX_ATTACHMENT_BYTES=26214400' .env.example` returns `1` ✓
- `grep -c '^ECHO_STUB_MODEL=gpt-5.4-mini' .env.example` returns `1` ✓
- `grep -c '^OPENAI_API_KEY=sk-REPLACE-ME' .env.example` returns `1` ✓ (unchanged from plan 04-01)
- `grep -c '^CHATKIT_DOMAIN_KEY=domain_pk_local_dev' .env.example` returns `1` ✓ (unchanged from plan 04-01)
- `grep -cE '^# \[Phase 4\] ChatKit' .env.example` returns `2` ✓ (two group-tag headers — original + new)
- D-07 lockstep: `USER_SESSION_SECRET=user-session-secret-change-me` byte-identical to `_DEV_DEFAULTS["user_session_secret"]` in services/backend/app/settings.py
- After `docker compose build backend && docker compose up -d backend`: `/app/runtime_attachments` exists, owned by `app:app`, writable (`touch /app/runtime_attachments/.test-writable && rm /app/runtime_attachments/.test-writable` succeeds)
- Settings smoke: `from app.settings import settings; settings.user_session_ttl_seconds == 3600; settings.frontend_origins == ['http://localhost:5173']; settings.max_attachment_bytes == 26214400; settings.echo_stub_model == 'gpt-5.4-mini'; settings.user_session_secret.get_secret_value() == 'user-session-secret-change-me'` — all 5 settings load cleanly
- Full backend test suite post-plan: `126 passed, 1 skipped, 46 warnings` (same as plan 04-09 baseline; no regressions)

## Task Commits

This plan ran 3 task commits:

1. **Task 1 — `docker-compose.yml` (backend.volumes block + top-level declaration)** — `61d7935` (feat) — 3 lines added; passes 3 grep gates + `docker compose -f docker-compose.yml config` parses cleanly + reports both the volume mount and top-level declaration.
2. **Task 2 — `docker-compose.override.yml` (backend_attachments entry alongside 4 bind mounts)** — `ad66678` (feat) — 1 line added; passes 7 grep gates (5 existing bind mounts + 2 user_frontend/admin_frontend node_modules) + `docker compose config` (auto-merge) shows the merged backend.volumes list.
3. **Task 3 — `.env.example` (+5 vars in new [Phase 4] block; existing USER_SESSION_SECRET line moved) + `services/backend/Dockerfile` (Rule 2 deviation: mkdir+chown for /app/runtime_attachments before USER app)** — `3e2338d` (feat) — 17 lines net added; passes 8 grep gates + D-07 lockstep verified + settings smoke clean + backend container's `/app/runtime_attachments` writable by `app:app` after build+recreate.

(Plan-metadata commit will be added in the final-commit step covering this SUMMARY.md, STATE.md, ROADMAP.md.)

## Files Created/Modified

- **`docker-compose.yml`** — MODIFIED. +3 lines net. Backend service spec gains a 2-line `volumes:` block with `- backend_attachments:/app/runtime_attachments` (Phase 4 D-05). Top-level `volumes:` block gains `backend_attachments:` declaration alongside existing `pg_data:`. Phase 1's existing structure (postgres/redis/crm/user-frontend/admin-frontend service blocks, networks block) byte-for-byte unchanged.
- **`docker-compose.override.yml`** — MODIFIED. +1 line net. Backend volumes list gains `- backend_attachments:/app/runtime_attachments` appended to the 4 existing bind mounts (app, tests, pyproject.toml, uv.lock). Phase 1's existing `command:` line (the `uv sync && uvicorn ... --reload` line), crm/user-frontend/admin-frontend overlay blocks, and top-level user_frontend_node_modules + admin_frontend_node_modules declarations all unchanged. backend_attachments is declared in the BASE compose file (Task 1), not redeclared here — Compose merges declarations across files.
- **`.env.example`** — MODIFIED. +11 lines, -1 line net. New `[Phase 4] ChatKit — user-session cookie + CORS + attachments` block inserted IMMEDIATELY AFTER the existing `[Phase 4] ChatKit — domain key + OpenAI auth` block (BEFORE the Phase 8 GRAFANA_ADMIN_PASSWORD block) with 5 env vars (USER_SESSION_SECRET, USER_SESSION_TTL_SECONDS, FRONTEND_ORIGINS, MAX_ATTACHMENT_BYTES, ECHO_STUB_MODEL). The existing USER_SESSION_SECRET line (added by plan 04-02 inside the original [Phase 4] block as a Rule-3 emergency fix) was moved OUT of the original block and INTO the new block with updated inline-comment style. Existing OPENAI_API_KEY and CHATKIT_DOMAIN_KEY lines unchanged. Existing Phase 1, 3, 7, 8 blocks byte-for-byte unchanged. D-07 lockstep preserved: `USER_SESSION_SECRET=user-session-secret-change-me` byte-identical to `_DEV_DEFAULTS["user_session_secret"]` in services/backend/app/settings.py.
- **`services/backend/Dockerfile`** — MODIFIED. +6 lines net (5 explanatory comments + 1 RUN mkdir+chown line). Inserted BEFORE the `USER app` directive. Pre-creates `/app/runtime_attachments` with `app:app` (uid 999) ownership so the Phase 4 named volume mounted at this path inherits the ownership at first creation. Mirrors Phase 2 services/crm/Dockerfile's `RUN mkdir -p /app/runtime_images && chown app:app /app/runtime_images` precedent that the plan's Task 1 `<read_first>` explicitly cites. Required by the plan's <verification> §6 (the directory must be writable by the container's runtime user); without it the AttachmentStoreImpl.write_file would fail with PermissionError at runtime.
- **`.planning/phases/04-chatkit-integration/04-10-SUMMARY.md`** — NEW (this file).

## Decisions Made

- **Moved existing USER_SESSION_SECRET line into the new [Phase 4] block.** Plan 04-02 added the var to the original [Phase 4] block (OPENAI_API_KEY + CHATKIT_DOMAIN_KEY) as a Rule-3 emergency fix because Settings module loads at import time and would crash without it. This plan reconciles by moving the line OUT of the original block and INTO the new block (where the user-session + CORS + attachments group lives). The verify gate `grep -c '^USER_SESSION_SECRET=user-session-secret-change-me' | grep -q '^1$'` requires EXACTLY ONE occurrence (no duplication), so re-adding the line to the new block while keeping the old line would have failed the gate. D-07 lockstep preserved (the string `user-session-secret-change-me` is byte-identical to `_DEV_DEFAULTS['user_session_secret']`).

- **Added Dockerfile mkdir+chown as a Rule 2 deviation.** The plan's <action> blocks (3 tasks) only edit YAML + .env files, but the plan's <verification> §6 explicitly requires `docker compose up -d backend && docker compose exec -T backend ls -la /app/runtime_attachments` to succeed. Without the Dockerfile fix, Docker creates the volume mount point owned by root:root on first volume creation; the container's `app:app` user (uid 999) gets PermissionError on write. Mirrors the Phase 2 CRM Dockerfile precedent that the plan's Task 1 `<read_first>` cites: `RUN mkdir -p /app/runtime_images && chown app:app /app/runtime_images`. Correctness-first scope add (Rule 2: required for the named volume to be usable by the runtime user).

- **Kept the named-volume entry in BOTH base and override compose files.** `make demo` uses `docker compose -f docker-compose.yml up` which SKIPS the override. If the entry were ONLY in the override, `make demo` would have a backend without the attachments volume — and prod-shaped builds would silently lose attachment persistence. Keeping the entry in BOTH makes both code paths land at the same `/app/runtime_attachments` directory backed by the same named volume; the override entry is redundant under `make dev` (Compose merges + dedupes) but makes the dev volumes-list explicit at a glance.

- **Did NOT add the Dockerfile fix to the override file.** The override only adds bind mounts (which are bind-mount paths, not image-baked dirs), so the mkdir+chown is purely an image-level concern. The base Dockerfile is shared by both `make demo` (full image) and `make dev` (image + override bind mounts on top). Single source of truth.

- **Did NOT pin uid/gid explicitly in the chown line.** Used the symbolic `app:app` form per Phase 2 CRM precedent. `app` is created by Phase 1 D-04 baseline (`groupadd --system app && useradd --system --gid app --create-home app`) at uid 999; the symbolic form is more readable and matches the rest of the Dockerfile's `--chown=app:app` flags.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing Critical Functionality] Plan's <verification> §6 requires `/app/runtime_attachments` to be writable by the container's runtime user, but the plan's <action> blocks only edit YAML/env files — without a Dockerfile change, the named volume's mount point is owned by root:root**

- **Found during:** Task 1 + Task 2 verification — running `docker compose up -d backend && docker compose exec -T backend ls -la /app/runtime_attachments` after the volume mount edits landed.
- **Issue:** After `docker compose up -d backend` (which Compose recreates because the volumes spec changed), the `/app/runtime_attachments` directory exists inside the container (Docker auto-creates volume mount points) but is owned by `root:root`. The container's `app:app` user (uid 999, set by Phase 1 D-04 baseline `USER app` directive in services/backend/Dockerfile line 49) gets `PermissionError: [Errno 13] Permission denied` on the first attempted write inside the dir. This blocks AttachmentStoreImpl.write_file (plan 04-06) at runtime — the entire CHAT-05 byte-persistence path would be broken end-to-end despite the named volume being correctly mounted.
- **Why Rule 2 (not Rule 4 architectural):** the fix is a small, well-precedented Dockerfile edit (Phase 2 services/crm/Dockerfile already does `RUN mkdir -p /app/runtime_images && chown app:app /app/runtime_images` at lines 60-61, and the plan's Task 1 `<read_first>` explicitly cites this precedent: "Phase 4 elaborates this with a true top-level named volume because attachments are user-uploaded vs CRM's baked-in seed images"). The plan author clearly INTENDED for the runtime user to own the dir; the omission is a Rule 2 missing-critical issue, not an architectural decision needing a checkpoint.
- **Fix:** Added 5 explanatory comment lines + 1 RUN mkdir+chown line to services/backend/Dockerfile BEFORE the `USER app` directive:
  ```dockerfile
  # Phase 4 D-05: pre-create the runtime_attachments mount-point with `app:app`
  # ownership so the named volume mounted at /app/runtime_attachments inherits
  # this ownership (Docker copies the underlying dir's ownership to the new
  # volume on first creation). Mirrors Phase 2 services/crm/Dockerfile's
  # `mkdir -p /app/runtime_images && chown app:app /app/runtime_images` precedent.
  RUN mkdir -p /app/runtime_attachments && chown app:app /app/runtime_attachments
  ```
  Then `docker compose down -v backend` (to clear the existing root-owned named volume) + `docker compose build backend` (to bake the mkdir+chown into the new image) + `docker compose up -d backend` (recreate with new image AND fresh named volume).
- **Files modified:** `services/backend/Dockerfile` (+6 lines).
- **Verification:** `docker compose exec -T backend ls -la /app/runtime_attachments` shows `drwxr-xr-x 2 app  app  4096 ... .` (owned by `app:app`, not `root:root`); `docker compose exec -T backend sh -c 'echo test > /app/runtime_attachments/.test && cat /app/runtime_attachments/.test && rm /app/runtime_attachments/.test'` succeeds (writable by the container's runtime user). Backend test suite stays at `126 passed, 1 skipped` (no regressions).
- **Committed in:** `3e2338d` (Task 3 commit; bundled with the .env.example edit because both edits land the same atomic "Phase 4 attachments infrastructure complete" change — the volume mount + the env vars + the runtime-user ownership are interlocked: any one of them missing would break the end-to-end byte path at runtime).

**2. [Rule 1 - Plan-Spec Bug Reconciliation] Existing USER_SESSION_SECRET line in .env.example would have caused the verify gate `count==1` to fail if a second USER_SESSION_SECRET line were added per the plan's spec**

- **Found during:** Task 3 — reading the existing .env.example before applying the new [Phase 4] block edit.
- **Issue:** Plan 04-02 added `USER_SESSION_SECRET=user-session-secret-change-me  # D-03 — separate from JWT_SECRET; rotated per FORK_CHECKLIST §2` to the EXISTING [Phase 4] block (between CHATKIT_DOMAIN_KEY and the Phase 8 block) as a Rule-3 emergency fix because Settings module loads at import time and would crash without the var. Plan 04-10's Task 3 `<action>` says "Insert IMMEDIATELY AFTER the `CHATKIT_DOMAIN_KEY=domain_pk_local_dev` line ... a new block" with `USER_SESSION_SECRET=user-session-secret-change-me` as the first line of the new block — but if I followed that literally, .env.example would have TWO `USER_SESSION_SECRET=user-session-secret-change-me` lines, and the plan's verify gate `grep -c '^USER_SESSION_SECRET=user-session-secret-change-me' .env.example | grep -q '^1$'` would fail with `grep -c` returning 2.
- **Why Rule 1 (not Rule 4):** the plan's intent is unambiguous (one occurrence of the var, in the new [Phase 4] block, matching _DEV_DEFAULTS verbatim per D-07). The plan-spec didn't account for plan 04-02's emergency placement of the var in the original block. Rule 1 (auto-fix bug) is the right disposition: the bug is the duplicate line, the fix is to delete the old line + add the new line in the new block, net zero duplicates.
- **Fix:** Used the `Edit` tool with old_string covering BOTH the original [Phase 4] block (OPENAI_API_KEY + CHATKIT_DOMAIN_KEY + the misplaced USER_SESSION_SECRET line) AND the trailing blank line + Phase 8 block header. The new_string keeps OPENAI_API_KEY and CHATKIT_DOMAIN_KEY unchanged, deletes the misplaced USER_SESSION_SECRET line, and adds the new [Phase 4] block (5 vars, including USER_SESSION_SECRET in its correct location with updated inline-comment style). Net effect: the old USER_SESSION_SECRET line is gone, the new USER_SESSION_SECRET line is in the new block, total occurrences = 1 (gate satisfied).
- **Files modified:** `.env.example` (+11 lines, -1 line; the -1 is the deleted misplaced line).
- **Verification:** `grep -c '^USER_SESSION_SECRET=user-session-secret-change-me' .env.example` returns `1` (gate passes). All 8 plan-defined grep gates fire correctly.
- **Committed in:** `3e2338d` (Task 3 commit; bundled because both this fix and the Dockerfile fix are part of the same atomic "Phase 4 infra complete" edit).

---

**Total deviations:** 2 auto-fixed (1 Rule-2 critical missing functionality — Dockerfile mount-point ownership; 1 Rule-1 plan-spec reconciliation — duplicate USER_SESSION_SECRET line from plan 04-02's emergency placement).

**Impact on plan:** Both deviations are correctness-first inside the plan's intended scope. Deviation 1 (Dockerfile fix) is REQUIRED for the plan's <verification> §6 to pass — without it, the plan's "directory exists and is writable" success criterion fails. Deviation 2 (USER_SESSION_SECRET line move) is REQUIRED for the plan's verify gate `count==1` to fire — without it, the gate fails on the duplicate line. Plan's substantive contracts — backend_attachments named volume mounted on backend in BOTH compose files + top-level declaration alongside pg_data + 5 new Phase 4 env vars under a second [Phase 4] group-tag block + D-07 lockstep on USER_SESSION_SECRET — are met exactly.

## Auth Gates Encountered

None — pure infrastructure edit with no external service required.

## Issues Encountered

- **`docker compose down -v backend` removes the named volume but ALSO attempts to remove pg_data + networks** — the `-v` flag removes ALL volumes associated with the project, not just the volumes attached to the named service. pg_data was preserved because postgres was still running (Compose refuses to remove a volume in use). networks survived because crm + frontends were still running on them. Net effect on this plan: backend_attachments was correctly removed (intended), pg_data was correctly preserved (lucky timing), but for future Dockerfile-fix iterations the safer command is `docker compose rm -fsv backend` (remove ONLY the backend container + its anonymous volumes; named volumes survive) or explicit `docker volume rm agentkit_scaffold_tech_demo_backend_attachments` after `docker compose down backend`. Documented for future plan executors editing Dockerfile + named volumes in lockstep.
- **`docker compose up -d backend` does NOT apply new volume mounts to an EXISTING running container** — Compose only recreates the container if the spec hash changed in a Compose-significant way; volume additions DO trigger this in Compose v2.x, BUT only if the volume is genuinely new (not already-present in the running container's spec). For this plan: the FIRST `docker compose up -d backend` after the Task 1 + Task 2 edits DID recreate the container (the named volume was new), but the directory was root-owned because the Dockerfile didn't yet have the mkdir+chown. The fix workflow was: `docker compose down -v backend && docker compose build backend && docker compose up -d backend` — explicit lifecycle to clear the bad volume + rebuild image + create fresh volume that inherits app:app from the new image's mkdir.
- **Pre-existing infra issues** — `make lint-backend` `.ruff_cache` permission, `pytest-cache-files-*` permission warnings, PyJWT InsecureKeyLengthWarning (24-byte dev placeholder), DeprecationWarning from chatkit named-widget classes, HTTP_413_REQUEST_ENTITY_TOO_LARGE deprecation (Starlette renamed to HTTP_413_CONTENT_TOO_LARGE in RFC 9110 lockstep) — all documented in plans 04-02..04-09 SUMMARYs. Not regressions introduced by this plan; Phase 8 DEPL-04 territory.

## User Setup Required

None — pure infra edit. The .env file (already on user's disk from `cp .env.example .env` per Phase 1 setup) needs the 5 new vars copied over, but since `_DEV_DEFAULTS` provides sensible defaults for ALL of them, a user who skips the .env update would still get a working backend (Settings falls back to dev defaults, which match the .env.example values verbatim per D-07 lockstep). For prod-shaped deployments, FORK_CHECKLIST §2 + §3 capture the rotation requirements.

## Next Phase Readiness

- **Wave 4 plan 04-11 (REQUIREMENTS.md + ARCHITECTURE.md spec reconciliation) unblocked.** Pure doc edits to drop legacy `client_secret` / `getClientSecret` references from CHAT-03 + CHAT-04 wording (D-19 LOCKED reconciled to cookie-only self-hosted) + add the §3.8 amendment paragraph documenting D-19. Will also reconcile CHAT-02's tracking line (now fully verified end-to-end by plan 04-09's smoke test) and reinforce CHAT-05's volume-backed status (this plan).

- **Phase 4 attachment-byte path is end-to-end usable.** A POST to `/api/chatkit/attachments/{id}/upload` (plan 04-08 endpoint) will:
  1. Hit the multipart-or-raw-bytes acceptance handler in services/backend/app/api/chatkit.py
  2. Delegate to AttachmentStoreImpl.write_file (plan 04-06)
  3. Run the 4 reject paths (oversize 413, unrecognized 415, allowlist miss 415, claim-vs-sniff mismatch 415) + empty-payload 400 hardening
  4. Persist bytes to `/app/runtime_attachments/{id}.{ext}` via `await asyncio.to_thread(path.write_bytes, data)` — THE NAMED VOLUME BACKING THIS PATH IS NOW MOUNTED AND WRITABLE BY app:app (this plan's Task 1 + Task 2 + Dockerfile fix).
  5. INSERT chatkit_attachments row (plan 04-04 migration; plan 04-06 ORM model)

  A subsequent GET to `/api/chatkit/attachments/{id}/content` will:
  1. Hit the cookie-protected handler with the user-session dep (plan 04-08)
  2. Delegate to AttachmentStoreImpl.read_file (plan 04-06)
  3. Run the D-17 per-conversation auth check (T-04-05 mitigation): row's `conversation_id` cross-checked against `context.user_session.conversation_id`; raise 403 on mismatch
  4. Read bytes from `/app/runtime_attachments/{id}.{ext}` via `await asyncio.to_thread(path.read_bytes)` — works because the volume is now mounted
  5. Return `Response(content=data, media_type=attachment.mime_type, headers={"Cache-Control": "private, max-age=300", "Content-Disposition": f'inline; filename="{attachment.name}"'})`

- **Phase 5 (Multi-Agent AI Core + Persist Observability) unblocked at the Phase 4 boundary.** All Phase 4 contracts (CHAT-01..CHAT-06) are now fully on-disk + infrastructure-ready:
  - CHAT-01 (POST /api/chatkit): plan 04-07 server + 04-08 router + 04-09 main.py mount; SC5 smoke test in plan 04-09 passes (1 chatkit_threads + ≥2 chatkit_items per POST).
  - CHAT-02 (exactly-once persistence): SC5 smoke test asserts the row counts per POST.
  - CHAT-03 (POST /api/chatkit/session — D-19 LOCKED reconciled): cookie-only self-hosted; 9 integration tests passing in plan 04-09.
  - CHAT-04 (sliding-cookie reissue): router-level dep wires it on every protected request.
  - CHAT-05 (attachment validation + storage): AttachmentStoreImpl validation pipeline (plan 04-06) + endpoint wiring (plan 04-08) + main.py mount (plan 04-09) + **named volume backing /app/runtime_attachments (THIS PLAN)**. End-to-end byte persistence is live.
  - CHAT-06 (CHATKIT_DOMAIN_KEY prod-secret gate): _DEV_DEFAULTS lockstep landed in plan 04-02; dev placeholder `domain_pk_local_dev` refuses production boot.

- **Phase 5 swap-point preserved.** This plan touches no Python code; the `respond()` body in `app/chatkit/server.py` still has exactly 1 `Runner.run_streamed(` call + 1 `stream_agent_response(` call (plan 04-07's `test_phase_5_swap_point_is_two_lines` invariant). Phase 5 swaps the run_streamed call with a triage-agent lookup + `hooks=PersistRunHooks(...)` argument; the stream_agent_response loop stays as-is. The 2-line-swap invariant holds.

- **No regressions in Phases 1-3 + plans 04-01..04-09.** Full backend test suite post-plan: `126 passed, 1 skipped, 46 warnings` (same as plan 04-09 baseline). The 1 skip is the pre-existing `test_no_crm_import.py` file-visibility skip (CRM dir not bind-mounted in backend container) — Phase 8 docker-hardening territory.

## Self-Check: PASSED

Verification of claimed commits and files:

- `docker-compose.yml` — FOUND. backend.volumes block has `- backend_attachments:/app/runtime_attachments`. Top-level `volumes:` declares both `pg_data:` and `backend_attachments:`. Existing service blocks unchanged.
- `docker-compose.override.yml` — FOUND. backend.volumes has the named-volume entry alongside the 4 bind mounts. Top-level volumes block (user_frontend_node_modules + admin_frontend_node_modules) unchanged.
- `.env.example` — FOUND. 7 Phase 4 env vars (2 in original block + 5 in new block). Two `[Phase 4] ChatKit` group headers. Existing Phase 1, 3, 7, 8 blocks unchanged.
- `services/backend/Dockerfile` — FOUND. New mkdir+chown line + 5 explanatory comment lines BEFORE `USER app`. Existing structure (multi-stage builder + runtime, COPY --chown=app:app, EXPOSE 8000, HEALTHCHECK, CMD) unchanged.
- `.planning/phases/04-chatkit-integration/04-10-SUMMARY.md` — FOUND (this file).
- Commit `61d7935` (Task 1 feat: docker-compose.yml) — FOUND in git log
- Commit `ad66678` (Task 2 feat: docker-compose.override.yml) — FOUND in git log
- Commit `3e2338d` (Task 3 feat: .env.example + Dockerfile) — FOUND in git log
- `docker compose -f docker-compose.yml config | grep -c 'backend_attachments'` returns `3` (1 service mount + 1 top-level declaration + 1 volume name in `name:` field)
- `docker compose config | grep -c 'backend_attachments'` returns `3` (auto-merged config)
- `docker compose exec -T backend ls -la /app/runtime_attachments` returns `drwxr-xr-x 2 app  app  4096 ... .` (owned by `app:app`, not `root:root`)
- `docker compose exec -T backend sh -c 'touch /app/runtime_attachments/.test && rm /app/runtime_attachments/.test && echo OK'` returns `OK` (writable)
- D-07 lockstep: `USER_SESSION_SECRET=user-session-secret-change-me` in .env.example matches `_DEV_DEFAULTS["user_session_secret"] = "user-session-secret-change-me"` in services/backend/app/settings.py byte-for-byte
- Settings smoke (`from app.settings import settings; print(settings.user_session_ttl_seconds, settings.frontend_origins, settings.max_attachment_bytes, settings.echo_stub_model)`): `3600 ['http://localhost:5173'] 26214400 gpt-5.4-mini` — all 5 new settings load cleanly
- Full backend test suite: `126 passed, 1 skipped, 46 warnings` (no regressions vs plan 04-09 baseline)

---
*Phase: 04-chatkit-integration*
*Completed: 2026-05-03*
