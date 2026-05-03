---
phase: 4
slug: chatkit-integration
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-05-03
---

# Phase 4 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution. Derived from 04-RESEARCH.md §14.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x + pytest-asyncio (asyncio_mode="auto") + httpx.AsyncClient |
| **Config file** | `services/backend/pyproject.toml` `[tool.pytest.ini_options]` (Phase 3) |
| **Quick run command** | `docker compose exec -T backend uv run pytest tests/test_chatkit_*.py tests/test_user_session_*.py tests/test_attachment_*.py tests/test_settings_chatkit.py -x` |
| **Full suite command** | `make test-backend` |
| **Estimated runtime** | ~30 seconds (full backend suite on dev laptop) |

---

## Sampling Rate

- **After every task commit:** Run quick command (chatkit + user_session + attachment + settings_chatkit subset)
- **After every plan wave:** Run `make test-backend` (full suite)
- **Before `/gsd-verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

> Provisional. Plans (PLAN.md task IDs) populate the `Task ID` column at plan-write; the `Test Type / Command / File` columns are anchored here so the planner picks them up directly.

| Req ID | Behavior | Test Type | Automated Command | Test File | Wave 0? |
|--------|----------|-----------|-------------------|-----------|---------|
| CHAT-01 | `POST /api/chatkit` mounted natively; ChatKitServer subclass delegates to `process()` | integration | `pytest tests/test_chatkit_endpoint_smoke.py::test_post_chatkit_returns_streaming_response -x` | `services/backend/tests/test_chatkit_endpoint_smoke.py` | ❌ Wave 0 |
| CHAT-02 | PgChatKitStore = ONLY write path for `chatkit_threads` + `chatkit_items` | integration | `pytest tests/test_chatkit_endpoint_smoke.py::test_post_chatkit_persists_thread_and_item_exactly_once -x` | `services/backend/tests/test_chatkit_endpoint_smoke.py` | ❌ Wave 0 |
| CHAT-03 | `POST /api/chatkit/session` issues HttpOnly cookie + returns `{conversation_id}` (Option A: NO `client_secret`) | unit + integration | `pytest tests/test_chatkit_session.py -x` | `services/backend/tests/test_chatkit_session.py` | ❌ Wave 0 |
| CHAT-04 | Sliding-TTL cookie reissue on every protected `/api/chatkit*` request (no separate refresh endpoint per Option A) | unit | `pytest tests/test_user_session_cookie.py::test_sliding_refresh_emits_new_set_cookie -x` | `services/backend/tests/test_user_session_cookie.py` | ❌ Wave 0 |
| CHAT-05 | Attachment validation: 4 reject paths (oversize 413, allowlist miss 415, MIME mismatch 415, accepted 200) | unit + integration | `pytest tests/test_attachment_validation.py -x` | `services/backend/tests/test_attachment_validation.py` | ❌ Wave 0 |
| CHAT-06 | Startup fails loudly if `chatkit_domain_key` placeholder while `ENVIRONMENT=production` | unit | `pytest tests/test_settings_chatkit.py -x` | `services/backend/tests/test_settings_chatkit.py` (extends test_settings.py) | ❌ Wave 0 |

*Status legend: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky · ❌ Wave 0 = file does not yet exist; Wave 0 task creates the harness*

---

## ROADMAP Success Criteria → Validation Dimension

| SC | Validation dimension | Coverage |
|----|---------------------|----------|
| SC1 | `POST /api/chatkit` is the SINGLE endpoint serving the ChatKit protocol | CHAT-01 (integration smoke) |
| SC2 | `POST /api/chatkit/session` mints session, requires server-side identity | CHAT-03 (Option A: cookie issuance + `conversation_id` return; the "near-expiry rotation" intent is satisfied by CHAT-04 sliding cookie reissue) |
| SC3 | Attachments rejected (413/415) on size/MIME-mismatch/allowlist | CHAT-05 (4-reject-path fixture-driven test) |
| SC4 | Startup fails loud on prod-with-dev-`chatkit_domain_key` | CHAT-06 (Settings prod-gate test extending Phase 3's pattern) |
| SC5 | Thread + item rows persist in Postgres exactly once via the Store | CHAT-02 (integration: pre/post row count assertions on `chatkit_threads` + `chatkit_items`) |

---

## Wave 0 Requirements

All 5 test files are **NEW** for Phase 4 (Wave 0 must create them before subsequent task waves can be sampled):

- [ ] `services/backend/tests/test_chatkit_session.py` — CHAT-03 (≥5 assertions: name validation 1..255 stripped non-empty; Conversation row insert; Set-Cookie header attrs HttpOnly + SameSite + Path; response shape `{conversation_id}` with no `client_secret` field; second-call same-name produces second Conversation row)
- [ ] `services/backend/tests/test_user_session_cookie.py` — CHAT-04 (≥5 assertions: valid cookie → handler success + new Set-Cookie reissued; expired → 401; missing → 401; tampered signature → 401; alg=none rejected)
- [ ] `services/backend/tests/test_attachment_validation.py` — CHAT-05 (4 reject paths + 1 accept path: 25MB+1 → 413; PNG bytes claimed `image/jpeg` → 415 mismatch; fake .exe claimed `image/png` → 415 allowlist miss; valid PNG → 200 + `chatkit_attachments` row inserted with `sniffed_mime=image/png`, `claimed_mime=image/png`, `size_bytes`, `filename`; cross-conversation auth: D-17 `conversation_id`-mismatch on `GET /content` → 403)
- [ ] `services/backend/tests/test_settings_chatkit.py` — CHAT-06 (extends Phase 3 `test_settings.py`: 2 new prod-gate cases — `chatkit_domain_key=domain_pk_local_dev` + `ENVIRONMENT=production` raises; `user_session_secret` placeholder + `ENVIRONMENT=production` raises; demo/development still skip)
- [ ] `services/backend/tests/test_chatkit_endpoint_smoke.py` — CHAT-01 + CHAT-02 + SC5 (integration with `Runner.run_streamed` mocked to yield a single fake `MessageItem`: ≥3 assertions — POST `/api/chatkit` returns 200 with `text/event-stream` content-type; pre-send `chatkit_threads` row count = N, post-send = N+1; pre-send `chatkit_items` row count = M, post-send = M+1; second send to same thread reuses thread, increments items only)

**Existing fixtures cover this** (`engine`, `session`, `client` from `services/backend/tests/conftest.py` per Phase 3 D-15) — no new conftest-level fixtures needed at Wave 0. Two test-file-local fixtures may be added during plan-write:
- `mock_runner_streamed` — monkeypatches `openai_agents.Runner.run_streamed` to yield a single fake stream event satisfying ChatKit's protocol (used by `test_chatkit_endpoint_smoke.py`)
- Real PNG/JPEG/WEBP/PDF byte fixtures — committed under `services/backend/tests/fixtures/attachments/` as small (<1KB) golden files (filetype.py sniffs the file-type magic bytes; small valid files suffice)

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Frontend cross-origin cookie traversal (Phase 7 dev shell) | CHAT-03 + CHAT-04 (cookie crosses `localhost:5173 → localhost:8000`) | Phase 7 user-FE not yet built; Phase 4 verifies via httpx.AsyncClient cookie fixture, but real-browser CORS preflight + `credentials: 'include'` lands in Phase 7 UAT | Phase 7 plan-phase will add `e2e/cookie-traversal.spec.ts` (Playwright) |
| OpenAI Agents SDK echo stub against the real OpenAI API | CHAT-01 (verifies live SDK contract) | Costs API budget; the echo stub is mocked at `Runner.run_streamed` level for Phase 4 unit tests | Optional: run `docker compose exec backend uv run python -m app.chatkit.dev_smoke` (planner may add a tiny dev script) once with a real `OPENAI_API_KEY` to confirm real-mode shape — NOT part of the test suite |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies (planner adds per-task `<acceptance_criteria>` referencing the commands above)
- [ ] Sampling continuity: no 3 consecutive tasks without an automated `<acceptance_criteria>` (planner enforces per Phase 3 03-11 gap closure pattern)
- [ ] Wave 0 covers all 5 NEW test files (`test_chatkit_session.py`, `test_user_session_cookie.py`, `test_attachment_validation.py`, `test_settings_chatkit.py`, `test_chatkit_endpoint_smoke.py`)
- [ ] No watch-mode flags in CI commands (matches Phase 3 — `make test-backend` is one-shot)
- [ ] Feedback latency < 30s (full suite estimated ~30s; per-file subset ~5–10s)
- [ ] `nyquist_compliant: true` set in frontmatter once Wave 0 lands

**Approval:** pending (set to approved YYYY-MM-DD when Wave 0 plan is verified green)
