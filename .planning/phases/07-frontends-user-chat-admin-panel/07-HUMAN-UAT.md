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
