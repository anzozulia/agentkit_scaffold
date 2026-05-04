---
phase: 6
slug: admin-rest-websocket-live-stream
status: executed
nyquist_compliant: true
wave_0_complete: true
created: 2026-05-04
executed: 2026-05-04
---

> **Post-execution note:** All Wave 0 dependencies installed (httpx-ws==0.9.0 + freezegun==1.5.5 in services/backend/pyproject.toml; both verified inside the backend container). All 7 Wave 0 test stub files populated by their owning plans (06-02 → test_pubsub_bus_protocol.py; 06-03 → test_admin_conversations_list.py + test_admin_conversation_detail.py; 06-04 → test_admin_agents.py; 06-05 → test_admin_stats_overview.py; 06-06 → test_admin_ws_conversation.py + test_admin_no_unauth.py). Per-task verification map was implemented as `<acceptance_criteria>` blocks inside each PLAN.md task rather than centralized here — the canonical truth is the per-plan PLAN.md acceptance criteria + the corresponding SUMMARY.md commit grids. Final test suite: **253 passed, 1 skipped** (zero regressions). Phase 6 verification: PASSED 5/5 must-haves (see 06-VERIFICATION.md).


# Phase 6 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x + pytest-asyncio + httpx.AsyncClient + httpx-ws + freezegun |
| **Config file** | services/backend/pyproject.toml + services/backend/pytest.ini (existing) |
| **Quick run command** | `docker compose exec -T backend uv run pytest -x -q tests/test_admin_*.py tests/test_pubsub_bus_protocol.py` |
| **Full suite command** | `docker compose exec -T backend uv run pytest -q` |
| **Estimated runtime** | ~30 seconds for Phase 6 admin/* tests, ~2 minutes for full backend suite |

---

## Sampling Rate

- **After every task commit:** Run quick command above (admin tests only)
- **After every plan wave:** Run full suite command
- **Before `/gsd-verify-work`:** Full suite must be green
- **Max feedback latency:** ~30 seconds for the per-task quick loop

---

## Per-Task Verification Map

> The planner will populate this table per-plan with concrete task IDs once plans are written.
> Each row maps a task to a Phase 6 requirement (REST-01..REST-06, WS-01..WS-04, AUTH-05, AUTH-06)
> and the automated test command that verifies the secure behavior.

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| (TBD by planner) | | | | | | | | | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] Add `httpx-ws==0.9.0` to `services/backend/pyproject.toml` `[project] dependencies` and regenerate `uv.lock`
- [ ] Add `freezegun==1.5.5` to `services/backend/pyproject.toml` `[project.optional-dependencies] dev` and regenerate `uv.lock`
- [ ] Extend `services/backend/tests/conftest.py` with `seed_conversation`, `seed_turns_and_tool_calls`, `seed_chatkit_items`, `valid_admin_jwt`, `expired_admin_jwt`, `unknown_admin_jwt` fixtures (Phase 4 D-09 conftest already binds `app.state.{bus, available_models, sessionmaker}` for ASGITransport — extend, don't replace)
- [ ] Create empty test stubs (RED): `tests/test_admin_conversations_list.py`, `tests/test_admin_conversation_detail.py`, `tests/test_admin_agents.py`, `tests/test_admin_stats_overview.py`, `tests/test_admin_ws_conversation.py`, `tests/test_pubsub_bus_protocol.py`, `tests/test_admin_no_unauth.py`
- [ ] (If researcher D-51 ships indexes) Generate Alembic migration for `turns(conversation_id, started_at)` + `turns(completed_at)` indexes; verify `alembic upgrade head` runs cleanly in CI

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Live WS stream rendered in admin demo | WS-01..WS-04 (FE consumption) | Phase 7 deliverable; Phase 6 only ships server contract | Phase 6 backend tests cover the server side; Phase 7 E2E covers admin UI rendering |
| Browser-strict subprotocol echo accepted | WS-02 | Server-side test confirms server echoes `Bearer.<jwt>` exactly; full handshake against a real browser is Phase 7 E2E concern | Phase 7 E2E (Playwright) opens admin conversation detail; verifies WebSocket connects without `1006` close |
| Multi-worker `--workers 2` SC #5 OR clause | SC #5 | Phase 6 satisfies via OR clause: `--workers 1` pinned + Protocol unit test. Real `--workers 2` Redis swap is v2 / commercial fork concern. | Verify code comment in `app/api/admin/ws.py` and `app/pubsub/bus.py` references the swap path; run `tests/test_pubsub_bus_protocol.py` to assert Protocol surface |
| `bus_events_dropped_total` Grafana panel | Phase 8 (TOOL-02) | Phase 6 reads bus; Phase 8 surfaces metric in Grafana. D-58 explicitly defers admin-dashboard surfacing. | Phase 8 Grafana provisioning JSON-as-code |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references (httpx-ws + freezegun + conftest extensions + test stubs)
- [ ] No watch-mode flags (pytest defaults are non-interactive; no `-f`/`--lf`-only patterns)
- [ ] Feedback latency < 60s for the per-task quick loop
- [ ] `nyquist_compliant: true` set in frontmatter once planner has populated the per-task verification map

**Approval:** pending — planner fills per-task table; reviewer signs off post-checker pass
