---
status: partial
phase: 07-frontends-user-chat-admin-panel
source: [07-VERIFICATION.md]
started: 2026-05-05T13:00:00Z
updated: 2026-05-05T13:00:00Z
---

## Current Test

[awaiting human testing]

## Tests

### 1. Live demo cold-start sanity walkthrough
expected: Each leg completes without console errors; ChatKit streams a real assistant response; the agent-name pill in admin Conversation Detail flips on a triage→subagent handoff; the Save toast 'updated. New instructions apply on the next user message.' appears.
result: [pending]

### 2. Mobile / responsive pass on real device or device emulator (Chrome DevTools mobile emulation, iPhone 14 + Pixel 7)
expected: User FE pre-chat card scales cleanly across sm/md/lg with no horizontal scroll; admin FE sidebar collapses to hamburger overlay below md; Conversations table swaps to card list on mobile; Conversation Detail two-card layout stacks vertically below lg; Dashboard KPI strip drops to 1-col on small viewports; no hover-only blockers on touch (Pitfall #23).
result: [pending]

### 3. Dark-mode contrast + accent parity across both FEs
expected: Toggle dark mode in both FEs; confirm WCAG-AA text contrast on body / muted / accent surfaces; confirm both FEs use a coherent blue-ish accent (D-05); confirm no remaining surfaces ship Tailwind v3-default fixed-light colors that ignore the dark-mode class.
result: [pending]

### 4. Cookie sliding-1h TTL persists user-FE chat across an idle gap > 1h
expected: Open user FE; send a message; idle 65 minutes; send another message; the chat session persists without re-prompting the name screen. Then delete the cookie and reload; the user is bounced back to the pre-chat name screen (UFE-04 supersedence path).
result: [pending]

### 5. AGNT-05 no-restart end-to-end
expected: Edit a triage agent's prompt instructions in the admin FE; save; switch to the user FE and send a new message; confirm the assistant's response reflects the edited instructions without any backend restart.
result: [pending]

## Summary

total: 5
passed: 0
issues: 0
pending: 5
skipped: 0
blocked: 0

## Gaps

## Gap captured during UAT (2026-05-05)

**Issue:** Both frontends shipped without per-service `.env` files. `apiClient.ts` (admin) and `lib/config.ts` (user) read `import.meta.env.VITE_BACKEND_URL`, but Vite loads `VITE_*` vars from the project's own `.env` (i.e. `services/{user,admin}-frontend/.env`), not from the repo-root `.env` (which only feeds docker-compose).

**Symptom:** Admin login form posted to `http://127.0.0.1:5174/undefined/api/admin/auth/login` — `VITE_BACKEND_URL` was `undefined`, so the path got string-concatenated with `${baseUrl}`.

**Hot-fix applied:** Created `services/admin-frontend/.env` and `services/user-frontend/.env` with `VITE_BACKEND_URL=http://localhost:8000` (and `VITE_CHATKIT_DOMAIN_KEY` for user FE). Both files are gitignored per existing `services/*/.env` rule.

**Permanent fix candidate (Phase 8 polish):** Either (a) add `services/{user,admin}-frontend/.env.example` documenting the required vars, or (b) add `env_file: .env` + explicit `environment: VITE_BACKEND_URL` to the FE compose blocks so the root `.env` flows through, or (c) bake into the README setup steps.

**Status:** Hot-fixed; both FEs reachable and login works. Phase 8 should pick a permanent solution.

## Gap captured during UAT (2026-05-05) — second issue

**Issue:** CORS preflight to `/api/admin/auth/login` blocked. Two compounding causes:

1. The user's `.env` was missing the `FRONTEND_ORIGINS` line entirely (only `.env.example` had it). Backend default of `["http://localhost:5173"]` doesn't include the admin-FE origin (5174).
2. `services/backend/app/settings.py:frontend_origins: list[str]` has a `@field_validator(mode='before')` that handles CSV strings, but pydantic-settings tries `json.loads()` on `list[str]` env vars BEFORE the validator runs. A CSV value like `http://a,http://b` raises `JSONDecodeError`, surfacing as `SettingsError: error parsing value for field "frontend_origins"`. The validator-only approach is dead code unless the field is annotated `Annotated[list[str], NoDecode]`.

**Hot-fix applied:** Added `FRONTEND_ORIGINS=["http://localhost:5173","http://localhost:5174","http://127.0.0.1:5173","http://127.0.0.1:5174"]` (JSON-list format) to user's `.env`. Backend boots; CORS preflight returns proper `access-control-allow-origin` header.

**Permanent fix candidate (Phase 8 polish):**
- Either annotate `frontend_origins: Annotated[list[str], NoDecode] = [...]` and let the existing validator handle CSV — matches the `.env.example` documentation which uses CSV.
- Or update `.env.example` + docs to use JSON-list format (less ergonomic but matches current pydantic-settings behavior).
- Also: have the demo profile auto-seed `FRONTEND_ORIGINS` so a fresh `.env.example → .env` clone works without a manual append.

## Gap captured during UAT (2026-05-05) — third issue

**Issue:** Browser POST to `http://localhost:8000/api/admin/auth/login` hangs forever ("Signing in…") despite OPTIONS preflight succeeding. Backend logs show the OPTIONS arriving (`OPTIONS /api/admin/auth/login HTTP/1.1 200 OK`) but no follow-up POST. `curl` from host to `localhost:8000` reproduces — GET hangs after TCP connect, never returns. Same backend hit from inside the docker network responds in ~40ms.

**Root cause:** Docker Desktop on macOS has a known intermittent bug where host→container POST forwarding on certain ports stops working after container restarts; OPTIONS (no body) sometimes still works. The CRM container on `:8001` was unaffected during the same session.

**Hot-fix applied:** Added Vite dev-server proxy in both `services/{user,admin}-frontend/vite.config.ts`:
```ts
proxy: { '/api': { target: 'http://backend:8000', changeOrigin: false, ws: false } }
```
Set `VITE_BACKEND_URL=` (empty) so `apiClient.ts` builds same-origin URLs (`/api/...`). Browser hits `:5174/api/*` → Vite proxies to `backend:8000` over the docker bridge → bypasses the flaky host-port forward.

**Permanent fix candidate (Phase 8 polish):**
- Bake the proxy config into both `vite.config.ts` files as the canonical dev-mode pattern (browser only needs to know `:5173/:5174` exists).
- Document `VITE_BACKEND_URL` as production-only (e.g. when nginx serves the FE) and demo profile (`make demo`) pre-builds with the absolute URL baked in.
- Note in `services/{user,admin}-frontend/README.md` that `make dev-*` uses Vite proxy by default.
- This also conveniently sidesteps CORS in dev (same-origin requests).

## Gap captured during UAT (2026-05-05) — fourth issue (BLOCKER)

**Issue:** After successful pre-chat session POST, the user-FE rendered a blank area where the ChatKit panel should be. Console clean (no errors), DOM contained `<openai-chatkit>` element but with no content.

**Root cause:** `services/user-frontend/index.html` is missing the script tag that loads the ChatKit web component bundle. `@openai/chatkit-react` only ships React bindings around `<openai-chatkit>`; the actual custom element runtime (which defines the element via `customElements.define("openai-chatkit", …)`) lives on a separate CDN-hosted script. Without it, the React component renders a `<openai-chatkit>` HTML element that the browser treats as an unknown empty element.

**Verified by inspection:** `node_modules/@openai/chatkit-react/dist/index.js` only checks `customElements.get("openai-chatkit")` — it never registers the element. `node_modules/@openai/chatkit/package.json` is type-defs only ("Type definitions for the ChatKit Web Component", no runtime).

**Hot-fix applied:** Added `<script src="https://cdn.platform.openai.com/deployments/chatkit/chatkit.js" async></script>` to `services/user-frontend/index.html` `<head>`. CDN URL responds 200 with 26KB of JS that bootstraps the `<openai-chatkit>` runtime.

**Permanent fix candidate (Phase 8 polish):**
- Bake the CDN script tag into both `index.html` files (admin-FE doesn't currently use ChatKit, but if it ever embeds the panel, same fix).
- Consider self-hosting the bundle for offline demo profile (Phase 8 demo hardening).
- Add a Vitest assertion that `index.html` contains the ChatKit script tag — would catch a future plan accidentally stripping it during a fork-template clean-up.

**Why Phase 7 missed this:** Forking from `customer-support` sample's HTML was a documented step in 07-01-PLAN, but the agent simplified `index.html` to bare bones and dropped the script reference. UI tests only mock ChatKit, so no Vitest run hits the blank-element symptom. Manual UAT was the only way to catch it.

## Gap captured during UAT (2026-05-05) — fifth issue (BLOCKER, Phase 5 origin)

**Issue:** First real chat message triggered `StreamError: There was an error while generating the assistant's response` in user-FE. Backend log: `ValueError: <Token ...> was created in a different Context` at `app/agents/hooks.py:332` inside `PersistRunHooks.on_agent_end`.

**Root cause:** `PersistRunHooks` calls `turn_id_var.set(uuid)` in `on_agent_start` (storing the returned token on the hook instance), then `turn_id_var.reset(token)` in `on_agent_end`. Python's `contextvars.Token` objects are bound to the `Context` they were obtained in — calling `reset()` from a different async `Task` raises `ValueError`. The Agents SDK's `final_output_hooks` runs `on_agent_end` inside `asyncio.gather(...)` which copies the current Context for each task; the resulting Context has the same Var values but is treated as distinct for `Token.reset()` purposes.

This is a Phase 5 design bug, not a Phase 7 regression. It's only triggered when a real Runner.run_streamed flow completes — the Phase 5 unit tests for hooks set/reset within the same Context, masking the bug.

**Hot-fix applied:** Both reset sites in `services/backend/app/agents/hooks.py` (lines 332 and 544 — happy path + error path) now wrap `turn_id_var.reset(token)` in `try/except ValueError` and fall back to `turn_id_var.set(None)`. Behavior identical when the Context matches; cross-Context resets no longer fail the stream.

**Permanent fix candidate (Phase 8 polish):**
- Replace token-based reset with `set(None)` unconditionally — simpler, no semantics change because no other code reads `turn_id_var` *after* a hook completes.
- OR thread `turn_id` via the `RunContextWrapper.context` field instead of a ContextVar (which is what `obs/logging.py` was likely added for in Phase 3, but the Agents SDK's hook lifecycle makes ContextVar the wrong shape).
- Add an integration test that drives a full `Runner.run_streamed` lifecycle and asserts no exception in the hook chain — would have caught this at Phase 5 verify time.

**Status:** Hot-fixed. Stream should now complete cleanly.

## Gap captured during UAT (2026-05-05) — sixth issue

**Issue:** Admin Conversation Detail page rendered the AI side of the chat history but no user messages — chat looked one-sided.

**Root cause (two compounding bugs):**

1. **Backend** (`services/backend/app/persistence/repos/conversation.py:347`) reads `it.data.get("role", "unknown")` from each ChatKit item — but ChatKit's actual JSONB payload uses `type: "user_message"|"assistant_message"`, not `role: "user"|"assistant"`. Every item came back to the FE with `role: "unknown"` and the Detail page filter `it.role === "user"` matched nothing.
2. **Admin FE** (`services/admin-frontend/src/pages/Conversations/Detail.tsx:37`) `extractItemText` reads `content.text` (flat string), but ChatKit stores text as `content: [{type: "input_text", text: "..."}]` (array of segments). Even after fixing the role mapping, message bodies would have rendered as JSON dumps.

Both were "the planner sketched a plausible payload shape; the agent built to the sketch; nobody hit a real ChatKit message until UAT."

**Hot-fix applied:**
- Backend: added `_derive_role(data)` helper that maps `data.type ∈ {user_message, assistant_message, system_message}` → `"user"|"assistant"|"system"`, with fallback to `data.role` for compatibility.
- Admin FE: `extractItemText` now also reads `content.content[].text` segments and joins them; flat-string branch retained as fallback.

**Verified post-fix:** Backend `/api/admin/conversations/{id}` returns 6 items with `role=user|assistant` correctly assigned (3 user / 3 assistant) for an existing conversation.

**Permanent fix candidate (Phase 8 polish):**
- Move `_derive_role` and `extractItemText` into a single shared decoder module (or generate types from a real ChatKit message JSON schema) — both layers were guessing the same shape independently.
- Add a fixture-based integration test that POSTs a real ChatKit message → reads back via `/api/admin/conversations/{id}` → asserts the rendered chat history has both sides. This is the sort of bug a "happy-path E2E" catches; the verifier's audit-style check did not.

**Status:** Hot-fixed. Admin Conversation Detail now shows the full back-and-forth.
