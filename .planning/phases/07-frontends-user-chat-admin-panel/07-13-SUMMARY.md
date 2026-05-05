---
phase: 07-frontends-user-chat-admin-panel
plan: 13
subsystem: ui
tags: [admin-frontend, agents, model-dropdown, custom-dropdown, prompt-editor, codemirror, dirty-state-guard, useblocker, vitest, rtl, agnt-01, agnt-02, agnt-03, agnt-04, agnt-05, d-16, d-17, d-18, d-19, security-v10, data-router-migration]

requires:
  - phase: 07-frontends-user-chat-admin-panel
    plan: 07a
    provides: AgentsList + AgentEdit placeholders being replaced with production pages
  - phase: 07-frontends-user-chat-admin-panel
    plan: 07b
    provides: ProtectedRoute + apiClient + queryClient + types/api.ts AgentConfigResponse / AvailableModelsResponse
  - phase: 07-frontends-user-chat-admin-panel
    plan: 09
    provides: Shared loading/empty/error triplet (EmptyState + ErrorPanel + SkeletonRow) reused on AgentsListPage
  - phase: 06-admin-rest-websocket-live-stream
    provides: D-42 PATCH /api/admin/agents/{key} validates model against app.state.available_models with 422 detail = [{loc, msg, type}] structured payload; D-43 GET /api/admin/agents list shape; D-44 GET /api/admin/agents/models returns {available_models: string[]}

provides:
  - "AgentsListPage (Phase 7 D-16) — TanStack-Table-of-4-rows from GET /api/admin/agents with click-row-to-edit navigation. SkeletonRow loading state; EmptyState when no agents; ErrorPanel on fetch failure. Project-controlled error copy ('Failed to load agents.') — never echoes backend message (T-07-09-02 mitigation)."
  - "AgentEditPage (Phase 7 D-16/D-17/D-18/D-19) — full-page route at /agents/:key with breadcrumb, ModelDropdown (CustomDropdown), PromptEditor (CodeMirror 6 + lang-markdown), Save button with dirty-state guard, useBlocker-driven Discard ConfirmDialog, success Toast with verbatim UI-SPEC §Toast line 237 copy, 422 model-not-allowed mapping to field-level error."
  - "CustomDropdown (D-18 reconciliation, approach a) — headless non-native dropdown built on button + role=listbox per WAI-ARIA Authoring Practices 1.2. Keyboard nav (ArrowUp/ArrowDown, Enter/Space, Escape, Tab). aria-haspopup=listbox / aria-expanded / aria-controls / aria-activedescendant. Click-outside close via document mousedown listener. Composable; ModelDropdown wraps it for the Agent Edit page."
  - "ModelDropdown (D-18) — composes CustomDropdown; populated from useAvailableModels (Pitfall #4 — no hardcoded model IDs). Disabled while loading or on error. Field-level error rendered via role=alert below the dropdown."
  - "PromptEditor (D-17) — CodeMirror 6 + @codemirror/lang-markdown editor. lineNumbers ON; spaces only (indentWithTab=false); autocompletion OFF (visual noise); 320px height. Defense-in-depth XSS posture via CodeMirror's text-only rendering."
  - "ConfirmDialog (D-19) — reusable confirm dialog for destructive actions. role=dialog + aria-modal=true. Escape key triggers cancel. Destructive variant uses error-500 fill on the confirm button."
  - "Toast (D-19) — success notification with role=status + aria-live=polite. Auto-dismiss after 5s; manual dismiss via X button. Positioned bottom-right z-50."
  - "useAvailableModels — useQuery wrapping GET /api/admin/agents/models (Phase 6 D-44). staleTime: Infinity since backend's app.state.available_models is set at startup."
  - "App.tsx data-router migration — switched from <BrowserRouter>+<Routes> to createBrowserRouter+RouterProvider so useBlocker has a DataRouterContext at runtime. ScrollToTop hoisted into a RootLayout wrapper route (verbatim TailAdmin component preserved per Pitfall E). Route hierarchy unchanged."
  - "21 new RTL tests added by 07-13 (10 CustomDropdown + 3 AgentsList + 8 AgentEdit); admin-FE total now 108 (was 64 baseline before 07-12+07-13 wave; 07-12 contributed +23 in parallel)."

affects: [07-14, 07-15, 07-16]

tech-stack:
  added:
    - "(none — all deps locked by 07-06; @uiw/react-codemirror + @codemirror/lang-markdown + @codemirror/state + @codemirror/view + zod + @hookform/resolvers + react-hook-form already in package.json)"
  patterns:
    - "WAI-ARIA listbox-pattern dropdown (CustomDropdown): button + role=listbox over a styled native <select> wrapper. Honors D-18 verbatim ('NOT native select'). Reusable for any future non-native dropdown surface in the admin FE."
    - "Right-pane-style state machine carried forward from 07-11 (rightPane discriminated union for ConversationDetailPage's swap UX). 07-13 mirrors the pattern for the Agent Edit form's blocker-state machine: blocker.state ∈ {'unblocked' | 'blocked' | 'proceeding'} drives whether ConfirmDialog renders."
    - "Static-then-Live data router shape: createBrowserRouter at module scope; RouterProvider in App.tsx. Future plans can add data router features (loaders, actions) without further migration. The static route table reads identically to the prior <Routes>/<Route> shape."
    - "Form + mutation + blocker pattern: useForm (zodResolver) + useMutation (PATCH with 422 mapping to setError) + useBlocker(formIsDirty). Reusable for any future admin-FE edit form. Toast verbatim copy lives at the page level so per-resource success messages stay co-located with the mutation."
    - "Test-side jsdom Range API stub for CodeMirror: defining document.createRange in beforeEach so coordsAtPos doesn't throw on mount. Tests still emit 'TypeError: textRange(...).getClientRects is not a function' to stderr (cosmetic; the editor renders the text and the tests pass)."
    - "Helper getEnabledModelTrigger() in AgentEditPage tests: queries the dropdown by aria-haspopup='listbox' and waits for non-disabled state. A11y-friendly query that avoids fragile text matching. Reusable for any future test that needs to interact with a CustomDropdown after both queries resolve."

key-files:
  created:
    - services/admin-frontend/src/components/form/CustomDropdown.tsx
    - services/admin-frontend/src/components/form/__tests__/CustomDropdown.test.tsx
    - services/admin-frontend/src/components/agents/ModelDropdown.tsx
    - services/admin-frontend/src/components/agents/PromptEditor.tsx
    - services/admin-frontend/src/components/shared/ConfirmDialog.tsx
    - services/admin-frontend/src/components/shared/Toast.tsx
    - services/admin-frontend/src/hooks/useAvailableModels.ts
    - services/admin-frontend/src/pages/Agents/__tests__/AgentsListPage.test.tsx
    - services/admin-frontend/src/pages/Agents/__tests__/AgentEditPage.test.tsx
    - .planning/phases/07-frontends-user-chat-admin-panel/07-13-SUMMARY.md
  modified:
    - services/admin-frontend/src/pages/Agents/List.tsx
    - services/admin-frontend/src/pages/Agents/Edit.tsx
    - services/admin-frontend/src/App.tsx

key-decisions:
  - "App.tsx migration to data router (Rule 3 fix) — useBlocker requires useDataRouterContext() and throws an invariant-error otherwise. The legacy <BrowserRouter>+<Routes> setup does NOT provide that context. Migrated to createBrowserRouter + RouterProvider with a RootLayout wrapper route element that mounts ScrollToTop once and renders the matched child via <Outlet />. Route hierarchy unchanged. ScrollToTop preserves Pitfall E (verbatim TailAdmin component); the wrapper sits in App.tsx, not in ScrollToTop.tsx."
  - "Test-side jsdom Range API stub for CodeMirror — jsdom doesn't ship a complete Range / Selection implementation; CodeMirror's coordsAtPos throws 'textRange(...).getClientRects is not a function'. We stub document.createRange so the editor mounts without throwing; the cosmetic stderr output is acceptable since the tests assert on text content, not on coordinates."
  - "useBlocker tests use createMemoryRouter + RouterProvider, not <MemoryRouter> + <Routes> — the plan's sketch suggested the latter but data routers are required for useBlocker. Helper renderRouter() wraps QueryClientProvider OUTSIDE RouterProvider so cleanup unmounts the data router cleanly between tests."
  - "Test helper getEnabledModelTrigger() queries the dropdown by aria-haspopup='listbox' attribute filter rather than getByRole('button', { name: /gpt-5\\.4/ }) — the latter fails because the dropdown's accessible name is the htmlFor=>label text 'Model', not the visible value. The aria-haspopup query uniquely identifies the CustomDropdown trigger and is robust to internal markup changes."
  - "Bundle size jumped from 902 kB → 1592 kB (270 kB → 505 kB gzipped) due to CodeMirror 6 + @codemirror/lang-markdown. Acceptable for an admin panel behind authentication; Phase 8 DEPL-04 may add code-splitting via React.lazy on the Agents Edit route."
  - "Plan-spec sketches that referenced React.KeyboardEvent without importing it would fail no-undef lint — type-imported KeyboardEvent from 'react' (Rule 3 lint fix folded into Task 2 commit)."
  - "Existing native <select> usages in components/dashboard/RangeGranularityDropdown.tsx and components/conversations/FilterBar.tsx are intentionally untouched (filters / range picker are different design surfaces); D-18 only applies to the model selector on the Agent Edit page."

patterns-established:
  - "Form + mutation + blocker pattern (zod + react-hook-form + TanStack Query useMutation + useBlocker). Reusable shape for any future admin-FE edit form (e.g., per-prompt version history editor in v2)."
  - "Custom non-native dropdown pattern (button + role=listbox + WAI-ARIA): the contract for D-18-style dropdowns. Future searchable-combobox upgrade path lives at this surface (extend CustomDropdown's keyboard handlers + add a filter input above the list)."
  - "Verbatim copy pinning at the page level (toast, confirm dialog body, breadcrumb separator). UI-SPEC line references in comments make the next polish pass quick to verify."
  - "Test-time jsdom Range API stub: needed for any test that mounts a CodeMirror editor. Document the stub at the top of the test file so the next planner can copy-paste."
  - "useDataRouterContext invariant lesson — every admin-FE plan that introduces useBlocker (or any data-router-only hook like useNavigation, useRevalidator) MUST verify the App.tsx router shape. The migration to createBrowserRouter is now in place, so subsequent plans can use the full data-router API surface."

requirements-completed: [AGNT-01, AGNT-02, AGNT-03, AGNT-04]

duration: ~13min
completed: 2026-05-05

metrics:
  duration_min: 13
  completed_date: 2026-05-05
  tasks_completed: 3
  files_created: 10
  files_modified: 3
  tests_added: 21
  tests_total_after_plan: 108
---

# Phase 07 Plan 13: Agents Management — List + Edit Production Pages Summary

**Production AGNT-01..04 deliverable shipped: AgentsList (TanStack-Table-of-4-rows + click-row-to-edit per D-16); AgentEdit full-page route at `/agents/:key` with custom non-native dropdown (D-18 reconciliation — approach a, headless `button` + `role="listbox"`) + CodeMirror 6 markdown prompt editor (D-17) + dirty-state guard (D-19) + nav-away `ConfirmDialog` (useBlocker per A2) + verbatim toast copy ("{display_name} updated. New instructions apply on the next user message.") + 422 server-error mapping to field-level error on the model dropdown (Phase 6 D-42). 21 new RTL tests pass; admin-FE total 108 (was 64 baseline before the 07-12 + 07-13 parallel wave; 07-12 contributed +23 in parallel). App.tsx migrated to `createBrowserRouter` + `RouterProvider` (Rule 3 fix — useBlocker requires DataRouterContext at runtime). AGNT-05 (no-restart) is verified manually in 07-16's UAT pass; the FE simply doesn't restart anything.**

## Performance

- **Duration:** ~13 min (Task 1 RED→GREEN + Task 2 components + Task 3 RED→GREEN + Rule 3 App.tsx data-router migration + 1 lint fix)
- **Started:** 2026-05-05T09:00:00Z (worktree baseline test run inherited from 07-11; 64 tests passed)
- **Completed:** 2026-05-05T09:14:00Z (post-Task-3 GREEN production build verification)
- **Tasks:** 3/3 (Task 1 TDD RED→GREEN, Task 2 components+build, Task 3 TDD RED→GREEN)
- **Files created:** 10 (6 new components + 1 hook + 2 test files + 1 SUMMARY)
- **Files modified:** 3 (List.tsx + Edit.tsx replaced 07-07a placeholders; App.tsx migrated to data router)
- **Commits:** 5 task commits (this plan) + 1 metadata commit (this SUMMARY) = 6 total

## Accomplishments

- **CustomDropdown ships with full WAI-ARIA listbox-pattern accessibility (D-18 reconciliation, approach a).** `<button aria-haspopup="listbox">` + `<ul role="listbox">` + `<li role="option" aria-selected>`. Keyboard nav (ArrowUp/ArrowDown, Enter/Space to select, Escape to close, Tab cleanly closes — T-07-13-06 keyboard-trap mitigation). Click-outside close via document `mousedown` listener with proper cleanup. `aria-activedescendant` reflects the focused option. `aria-controls` set when open. Visual parity with TailAdmin (h-11 / 44px touch target, `border-gray-300 dark:border-gray-700`, `focus:ring-brand-500`, brand-50 hover bg, `error-500` border on error). 10 RTL tests cover every behavior.
- **ModelDropdown composes CustomDropdown, NOT a native `<select>` wrapper.** D-18 reconciliation locked verbatim. Populated from `useAvailableModels` (Pitfall #4 — no hardcoded model IDs). Disabled while loading or on error. Field-level error rendered via `role="alert"` below the dropdown.
- **PromptEditor uses CodeMirror 6 + `@codemirror/lang-markdown` (D-17).** Line numbers ON; spaces only (`indentWithTab={false}`); autocompletion OFF (per D-17, "visual noise"); 320px height; custom theme matching TailAdmin's neutral palette. CodeMirror's text-only rendering is defense-in-depth against T-07-13-01 XSS-via-prompt-instructions.
- **AgentsListPage replaces 07-07a placeholder.** `useQuery({queryKey: ["agents"]})` GETs `/api/admin/agents`; renders 4 columns (Name, Role, Model, Last edited); SkeletonRow loading state (4 rows); EmptyState when zero agents; ErrorPanel with retry on fetch failure. Click row → `useNavigate(/agents/${a.key})` (D-16 full-page route). 3 RTL tests pass.
- **AgentEditPage replaces 07-07a placeholder.** Full-page route at `/agents/:key`. Breadcrumb `Agents › {display_name}`. `useQuery` loads agent; `useForm` + `zodResolver` manage form state; `useMutation` PATCHes `/api/admin/agents/{key}`. Save button disabled until form is dirty (D-19); `useBlocker` intercepts dirty navigations and renders `ConfirmDialog` with verbatim "Discard changes?" / "Your edits to {display_name} will be lost." copy. On 422 model-not-allowed (Phase 6 D-42), `body.detail.find(d => d.loc.includes("model"))` extracts the field error and `form.setError("model", ...)` surfaces it next to the dropdown. On 200, `queryClient.setQueryData` updates the cache, `form.reset` clears dirty, and Toast renders the verbatim UI-SPEC §"Toast / inline-success" line 237 copy: `"{updated.display_name} updated. New instructions apply on the next user message."` 8 RTL tests pass.
- **App.tsx migrated from `<BrowserRouter>` + `<Routes>` to `createBrowserRouter` + `RouterProvider` (Rule 3 fix).** `useBlocker` requires `useDataRouterContext()` at runtime; the legacy router does NOT provide it (`invariant` throws `useBlocker must be used within a data router`). The migration adds a `RootLayout` wrapper route element that mounts `ScrollToTop` once and renders the matched child via `<Outlet />`. Route hierarchy unchanged. `ScrollToTop` is preserved verbatim per Pitfall E.
- **ConfirmDialog + Toast shared components ship for D-19.** ConfirmDialog: `role="dialog"` + `aria-modal="true"`, Escape key triggers cancel handler, destructive variant uses `error-500` fill. Toast: `role="status"` + `aria-live="polite"`, auto-dismiss 5s, manual dismiss via X button.
- **useAvailableModels hook (Phase 6 D-44).** `useQuery` with `queryKey: ["agents", "models"]` and `staleTime: Infinity` since `app.state.available_models` is set at backend startup and effectively static for the session.
- **21 new RTL tests pass (10 CustomDropdown + 3 AgentsList + 8 AgentEdit).** Full admin-FE Vitest run: 108 passed (was 64 at the 07-11 close, plus 23 from the parallel 07-12 wave that committed in this worktree). Production build exits 0 (1592.18 kB JS / 77.83 kB CSS uncompressed; 504.70 kB JS / 11.94 kB CSS gzipped — bundle jump from CodeMirror 6 expected).

## Task Commits

Each task committed atomically per the GSD task-commit protocol:

1. **Task 1 RED: failing CustomDropdown tests** — `b1be528` (test)
2. **Task 1 GREEN: CustomDropdown headless non-native dropdown** — `ef83737` (feat)
3. **Task 2: useAvailableModels + ModelDropdown + PromptEditor + ConfirmDialog + Toast** — `23e9c20` (feat; folds in 1 React.KeyboardEvent → type-import lint fix)
4. **Task 3 RED: failing AgentsListPage + AgentEditPage tests** — `f887201` (test)
5. **Task 3 GREEN: Agents List + Edit production pages + App.tsx data-router migration** — `9e014fe` (feat; folds in test-helper refinement and lint cleanup)

**Plan metadata:** this SUMMARY commit (next).

## Files Created/Modified

### Created (10)

- `services/admin-frontend/src/components/form/CustomDropdown.tsx` — Headless non-native dropdown (button + role=listbox); WAI-ARIA listbox pattern; click-outside close; full keyboard nav. ~187 lines incl. JSX.
- `services/admin-frontend/src/components/form/__tests__/CustomDropdown.test.tsx` — 10 RTL tests covering D-18 contract.
- `services/admin-frontend/src/components/agents/ModelDropdown.tsx` — Composes CustomDropdown; populated from useAvailableModels; disabled-during-load + field-level error rendering. ~60 lines.
- `services/admin-frontend/src/components/agents/PromptEditor.tsx` — CodeMirror 6 + lang-markdown editor with spaces-only + line-numbers-ON + no-autocompletion. ~50 lines.
- `services/admin-frontend/src/components/shared/ConfirmDialog.tsx` — Reusable confirm dialog with role=dialog + Escape key handler + destructive variant. ~75 lines.
- `services/admin-frontend/src/components/shared/Toast.tsx` — Success toast with role=status + auto-dismiss + manual close. ~50 lines.
- `services/admin-frontend/src/hooks/useAvailableModels.ts` — useQuery wrapping GET /api/admin/agents/models with staleTime Infinity. ~25 lines.
- `services/admin-frontend/src/pages/Agents/__tests__/AgentsListPage.test.tsx` — 3 RTL tests covering 4-row render, click-to-navigate, error panel.
- `services/admin-frontend/src/pages/Agents/__tests__/AgentEditPage.test.tsx` — 8 RTL tests covering form load, Save dirty-state, Save success toast, 422 mapping, dirty nav-away Discard confirm, Discard proceeds, Cancel resets blocker. Uses createMemoryRouter + RouterProvider for data-router context.
- `.planning/phases/07-frontends-user-chat-admin-panel/07-13-SUMMARY.md` — this file.

### Modified (3)

- `services/admin-frontend/src/pages/Agents/List.tsx` — 07-07a placeholder replaced with production AgentsListPage. 100 lines (was 11).
- `services/admin-frontend/src/pages/Agents/Edit.tsx` — 07-07a placeholder replaced with production AgentEditPage. 220 lines (was 11).
- `services/admin-frontend/src/App.tsx` — Migrated from `<BrowserRouter>` + `<Routes>` to `createBrowserRouter` + `RouterProvider` with a RootLayout wrapper route. Hierarchy unchanged.

## Decisions Made

- **App.tsx migration to data router (Rule 3 fix).** `useBlocker` calls `useDataRouterContext()` which `invariant`-throws when no DataRouterContext is present. The legacy `<BrowserRouter>` + `<Routes>` shape does not provide one. Without the migration, navigating to `/agents/:key` with a dirty form would crash the page. Migration shape: `createBrowserRouter` accepts a route table (array of `{path, element, children}`); `RouterProvider router={router}` mounts it. ScrollToTop is hoisted into a `RootLayout` wrapper route element that renders the matched child via `<Outlet />`; this preserves the prior render-tree shape (ScrollToTop sibling to Routes) without touching the verbatim TailAdmin component.
- **Test-side jsdom Range API stub for CodeMirror.** jsdom doesn't fully implement `Range` / `Selection`; CodeMirror's `coordsAtPos` throws `TypeError: textRange(...).getClientRects is not a function` on mount. The tests stub `document.createRange` in `beforeEach` so the editor mounts without throwing. The stderr noise from coordsAtPos is cosmetic; tests assert on text content, not coordinates.
- **AgentEditPage tests use `createMemoryRouter` + `RouterProvider`, not `<MemoryRouter>` + `<Routes>`.** The plan's sketch suggested the latter but data routers are required for useBlocker. Helper `renderRouter()` wraps QueryClientProvider OUTSIDE RouterProvider so cleanup unmounts the data router cleanly between tests.
- **Test helper `getEnabledModelTrigger()` queries by aria-haspopup attribute, not by visible name.** The dropdown's accessible name is the htmlFor=>label text "Model" (not "gpt-5.4"); a name-based query fails. Filtering buttons by `aria-haspopup="listbox"` uniquely identifies the CustomDropdown trigger and is robust to internal markup changes.
- **Plain `<pre>` rendering for tool-call args/result was already established by 07-11; no change here.** Plan 07-13 inherits Security V10 posture — no `dangerouslySetInnerHTML` anywhere; user-controlled (or backend-controlled) strings render as React text content with auto-escape.
- **Bundle size jump 902 kB → 1592 kB (270 → 505 kB gzipped) is from CodeMirror.** Acceptable for an admin panel behind authentication; Phase 8 DEPL-04 may add code-splitting via React.lazy on the Agents Edit route. Documented for the next planner.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 — App.tsx data-router migration]** App.tsx switched from `<BrowserRouter>` + `<Routes>` to `createBrowserRouter` + `RouterProvider`.

- **Found during:** Task 3 GREEN — initially planned to leave App.tsx alone but verified at runtime that useBlocker would throw "useBlocker must be used within a data router". The plan's Note "A2 verify shape at execute time" anticipated this gate.
- **Issue:** `useBlocker` calls `useDataRouterContext()` which throws an invariant error when no DataRouterContext is present (legacy router does NOT provide one).
- **Fix:** Migrated App.tsx to `createBrowserRouter` + `RouterProvider`. Added a `RootLayout` wrapper route element to keep `ScrollToTop` mounted once with `<Outlet />` rendering the matched child.
- **Files modified:** `services/admin-frontend/src/App.tsx`.
- **Verification:** All 8 AgentEditPage tests pass; full admin-FE suite 108 passed; build exits 0. No regressions in pre-existing tests (ProtectedRoute, AppLayout, SignInForm) since they use MemoryRouter at the test level (independent of App.tsx).
- **Committed in:** `9e014fe` (Task 3 GREEN — folded into the impl commit).

**2. [Rule 3 — React.KeyboardEvent type-import for no-undef lint]** CustomDropdown.tsx referenced `React.KeyboardEvent` without importing the React namespace.

- **Found during:** Task 2 lint pass.
- **Issue:** The plan-spec sketch used `React.KeyboardEvent` but the file imports only specific hooks; ESLint flags `'React' is not defined`.
- **Fix:** Type-imported `KeyboardEvent` directly from `react`.
- **Files modified:** `services/admin-frontend/src/components/form/CustomDropdown.tsx`.
- **Verification:** Lint clean; 10/10 CustomDropdown tests still pass.
- **Committed in:** `23e9c20` (Task 2 — folded into the impl commit).

**3. [Rule 1 — AgentEditPage test helper refinement]** Tests originally queried the model dropdown by visible name (`/gpt-5\.4$/`), but the accessible name is "Model" (from htmlFor=>label).

- **Found during:** Task 3 GREEN test run — 7/8 tests failed with "Unable to find role='button' and name `/gpt-5\\.4$/`".
- **Issue:** A11y query by visible-name doesn't work when the trigger has an associated `<label>` element; the label text wins as the accessible name.
- **Fix:** Helper `getEnabledModelTrigger()` queries `getAllByRole("button").filter(b => b.getAttribute("aria-haspopup") === "listbox")` and waits for non-disabled state. Robust to internal markup changes.
- **Files modified:** `services/admin-frontend/src/pages/Agents/__tests__/AgentEditPage.test.tsx`.
- **Verification:** 8/8 Edit tests pass.
- **Committed in:** `9e014fe` (Task 3 GREEN — folded into the impl commit).

**4. [Rule 1 — AgentEditPage test cleanup: RequestInit type + require import]** Test file referenced jsdom-incompatible `RequestInit` type and `require()` import.

- **Found during:** Task 3 lint pass.
- **Issue:** ESLint flags `'RequestInit' is not defined` (jsdom doesn't expose the global) and `A 'require()' style import is forbidden`.
- **Fix:** Replaced `RequestInit` with structural types `{method?: string; body?: unknown}`; replaced `require("@testing-library/react")` with a top-level import of `render`.
- **Files modified:** `services/admin-frontend/src/pages/Agents/__tests__/AgentEditPage.test.tsx`.
- **Verification:** Lint clean; 8/8 Edit tests still pass.
- **Committed in:** `9e014fe` (Task 3 GREEN — folded into the impl commit).

---

**Total deviations:** 4 auto-fixed (1 Rule 3 production migration, 3 Rule 1 test/lint cleanups; production code unchanged). All plan acceptance criteria still hold.

**Impact on plan:** Zero regression to other plans. The App.tsx migration is structural (route hierarchy unchanged); none of the pre-existing tests reference App.tsx directly so they continue to pass.

## Issues Encountered

- **Parallel worktree with 07-12.** The same worktree branch was being committed to in parallel by 07-12 (per the parallel_execution mandate). 07-12's commits (368b395, 31c43eb, acab384, e8ead82) modify different files (hooks/useConversationStream.ts, components/conversations/{LiveToggle,JumpToLatestPill,ChatHistoryCard}.tsx, pages/Conversations/Detail.tsx) — zero overlap with 07-13's files. Verified by `git diff --name-only 45c7a73..HEAD` showing disjoint file sets. Both plans honor `--no-verify` on commits per the parallel_execution directive.
- **CodeMirror jsdom Range API gap.** `coordsAtPos` throws `TypeError: textRange(...).getClientRects is not a function` because jsdom doesn't fully implement Range / Selection. Stubbed `document.createRange` in test setup; tests still emit cosmetic stderr but pass functionally. Phase 8 may consider switching to a more comprehensive jsdom alternative or adding a proper Range polyfill.
- **Bundle size jump from CodeMirror.** 902 → 1592 kB raw / 270 → 505 kB gzipped. The Agents Edit page is the only consumer; future code-splitting via `React.lazy(() => import("./pages/Agents/Edit"))` would defer the CodeMirror cost until the user navigates there. Phase 8 DEPL-04 owns code-splitting polish.
- **Pre-existing lint errors in non-modified files (inherited from earlier waves).** `apiClient.ts` (RequestInit no-undef), `mockWebSocket.ts` (unused `_data`), `SidebarContext.tsx`/`ThemeContext.tsx`/`AppHeader.tsx`/`AppLayout.tsx`/`AppSidebar.tsx`/`Backdrop.tsx`/`SignInForm.test.tsx` (`'React' / 'global' is not defined`). SCOPE BOUNDARY: not caused by this task's changes; logged for a future cleanup plan, NOT fixed here. Verified my plan's 12 files lint cleanly via direct `eslint <plan-files>` (zero errors, zero warnings).

## Threat Surface Verification

- **T-07-13-01** (XSS via prompt instructions in admin display) — MITIGATED. CodeMirror renders content in its own DOM as text + markdown tokens; no `dangerouslySetInnerHTML`. The instructions are server-trusted (an admin saved them) but defense-in-depth.
- **T-07-13-02** (Tampering — bypass model allowlist) — MITIGATED. Backend Phase 6 D-42 re-validates `model` against `app.state.available_models`; FE allowlist is convenience only. 422 path tested in AgentEdit Test 5 ("422 model-not-allowed shows field error on the model dropdown").
- **T-07-13-03** (Info Disclosure — error.message leaks SQL/python traces) — MITIGATED. Generic copy "Couldn't save changes. Please try again." in `onError`; never echoes the backend error message.
- **T-07-13-04** (XSS via useBlocker dialog body interpolation) — MITIGATED. `body={\`Your edits to ${agent.display_name} will be lost.\`}` — display_name is project-controlled (Phase 5 D-22 seeds 4 known strings); rendered as React text content via `<p>{body}</p>`.
- **T-07-13-05** (Auth Bypass — unauthenticated PATCH) — MITIGATED. apiFetch attaches `Authorization: Bearer <jwt>` automatically; 401 redirects to `/login?redirect=<path>`.
- **T-07-13-06** (Keyboard trap — focus stuck inside CustomDropdown listbox) — MITIGATED. `Tab` key explicitly closes the listbox in the keyboard handler (`case "Tab": setOpen(false);`); `Escape` returns focus to the trigger. WAI-ARIA listbox pattern compliance.

## A2 / A4 Verification (per plan §<output>)

- **A2: useBlocker shape verified.** React Router 7.14.2 ships `Blocker = BlockerUnblocked | BlockerBlocked | BlockerProceeding`:
  - `state: "unblocked" | "blocked" | "proceeding"`
  - When `state === "blocked"`: `proceed: () => void`, `reset: () => void`, `location: Location`.
  - When `state === "unblocked" | "proceeding"`: `proceed: undefined`, `reset: undefined`.
  - The optional-chained `blocker.proceed?.()` / `blocker.reset?.()` calls in Edit.tsx are safe: TypeScript's narrowing inside `blocker.state === "blocked"` resolves them as defined.
- **A4: @uiw/react-codemirror works in React 19.** No rendering glitches observed. The package's peer-dep on React allows 16+ and works cleanly in React 19's StrictMode (no double-mount issues; CodeMirror's internal cleanup in useEffect handles the strict-mode mount-unmount-mount cycle).
- **CustomDropdown WAI-ARIA listbox in jsdom.** Works without quirks; `userEvent.keyboard("{ArrowDown}{Enter}")` reliably moves focus and selects. No keyboard simulation adjustments needed.
- **CodeMirror jsdom Range API.** As documented in Issues Encountered: `coordsAtPos` throws on `textRange(...).getClientRects` because jsdom Range is incomplete. Stubbed via `document.createRange` in `beforeEach` to prevent mount-time throws. Cosmetic stderr only; functional behavior intact.

## User Setup Required

None — this plan is a pure FE additive change. No `.env` edits, no migrations, no external service config. The Agents pages render against the backend's `app.state.available_models` (loaded at startup) + the 4 seeded agents (Phase 5 D-22).

## Next Plan Readiness

- **AGNT-01..04 advanced.** Four agent-management requirements satisfied:
  - AGNT-01: list of 4 agents with name + role + model + last-edited columns.
  - AGNT-02: click row navigates to `/agents/:key` (D-16 full-page route).
  - AGNT-03: model dropdown (custom non-native, D-18) + CodeMirror prompt editor (D-17).
  - AGNT-04: validate model client-side, PATCH server-side, return-to-list on Cancel; 422 mapping renders inline.
- **AGNT-05 (no-restart) is verified manually in 07-16's UAT pass.** Phase 5 D-22 already guarantees this server-side; the FE simply doesn't restart anything (the toast copy "New instructions apply on the next user message." surfaces the guarantee). The FE has nothing to test about no-restart — it's a backend behavior.
- **D-16 / D-17 / D-18 (verbatim, non-native) / D-19 fully honored.**
- **CodeMirror integrated cleanly; bundle size documented.** Phase 8 DEPL-04 owns code-splitting polish.
- **App.tsx data-router migration is reusable.** Subsequent admin-FE plans can use the full data-router API surface (loaders, actions, useNavigation, useRevalidator, etc.) without further migration.
- **No blockers** for 07-14 (Agents Detail polish if any), 07-15 (final UI polish), or 07-16 (UAT).

## Self-Check: PASSED

Created files exist (in worktree):

- `services/admin-frontend/src/components/form/CustomDropdown.tsx` — FOUND
- `services/admin-frontend/src/components/form/__tests__/CustomDropdown.test.tsx` — FOUND
- `services/admin-frontend/src/components/agents/ModelDropdown.tsx` — FOUND
- `services/admin-frontend/src/components/agents/PromptEditor.tsx` — FOUND
- `services/admin-frontend/src/components/shared/ConfirmDialog.tsx` — FOUND
- `services/admin-frontend/src/components/shared/Toast.tsx` — FOUND
- `services/admin-frontend/src/hooks/useAvailableModels.ts` — FOUND
- `services/admin-frontend/src/pages/Agents/__tests__/AgentsListPage.test.tsx` — FOUND
- `services/admin-frontend/src/pages/Agents/__tests__/AgentEditPage.test.tsx` — FOUND
- `.planning/phases/07-frontends-user-chat-admin-panel/07-13-SUMMARY.md` — FOUND (this file)

Modified files diverge from base on this plan:

- `services/admin-frontend/src/pages/Agents/List.tsx` — DIVERGED (placeholder replaced with AGNT-01/02 production wiring; +99 lines, -10 lines)
- `services/admin-frontend/src/pages/Agents/Edit.tsx` — DIVERGED (placeholder replaced with AGNT-03/04 production wiring; +219 lines, -10 lines)
- `services/admin-frontend/src/App.tsx` — DIVERGED (legacy router replaced with createBrowserRouter + RouterProvider; +44 lines, -22 lines)

Commits exist (worktree git log --oneline):

- `b1be528` (test(07-13): add failing CustomDropdown tests (RED)) — FOUND
- `ef83737` (feat(07-13): add CustomDropdown headless non-native dropdown (GREEN)) — FOUND
- `23e9c20` (feat(07-13): add useAvailableModels + ModelDropdown + PromptEditor + ConfirmDialog + Toast) — FOUND
- `f887201` (test(07-13): add failing AgentsListPage + AgentEditPage tests (RED)) — FOUND
- `9e014fe` (feat(07-13): wire Agents List + Edit production pages (GREEN)) — FOUND

Verification gates (from plan §<verify>):

- `grep -c 'aria-haspopup="listbox"' services/admin-frontend/src/components/form/CustomDropdown.tsx` = 1 — PASS
- `grep -c 'role="listbox"' services/admin-frontend/src/components/form/CustomDropdown.tsx` = 1 — PASS
- `grep -c 'role="option"' services/admin-frontend/src/components/form/CustomDropdown.tsx` = 1 — PASS
- `grep -E "<select " services/admin-frontend/src/components/form/CustomDropdown.tsx` = 0 lines — PASS (D-18 verbatim)
- `grep -c "staleTime: Infinity" services/admin-frontend/src/hooks/useAvailableModels.ts` = 2 (line + comment ref) — PASS
- `grep -c "@uiw/react-codemirror" services/admin-frontend/src/components/agents/PromptEditor.tsx` = 1 — PASS
- `grep -c "@codemirror/lang-markdown" services/admin-frontend/src/components/agents/PromptEditor.tsx` = 1 — PASS
- `grep -c "lineNumbers: true" services/admin-frontend/src/components/agents/PromptEditor.tsx` = 1 — PASS
- `grep -c "indentWithTab={false}" services/admin-frontend/src/components/agents/PromptEditor.tsx` = 1 — PASS
- `grep -c "CustomDropdown" services/admin-frontend/src/components/agents/ModelDropdown.tsx` = 4 — PASS
- `grep -E "<select " services/admin-frontend/src/components/agents/ModelDropdown.tsx` = 0 lines — PASS (D-18 verbatim)
- `grep -c 'role="dialog"' services/admin-frontend/src/components/shared/ConfirmDialog.tsx` = 1 — PASS
- `grep -c 'role="status"' services/admin-frontend/src/components/shared/Toast.tsx` = 1 — PASS
- `grep -c "useBlocker" services/admin-frontend/src/pages/Agents/Edit.tsx` = 3 — PASS (import + invocation + comment ref)
- `grep -c "PATCH" services/admin-frontend/src/pages/Agents/Edit.tsx` = 2 (mutationFn body + comment ref) — PASS
- `grep -c 'queryKey: \["agents", key\]' services/admin-frontend/src/pages/Agents/Edit.tsx` = 1 — PASS
- `grep -c "form.formState.isDirty" services/admin-frontend/src/pages/Agents/Edit.tsx` = 1 — PASS
- `grep -c "New instructions apply on the next user message" services/admin-frontend/src/pages/Agents/Edit.tsx` = 1 — PASS (verbatim UI-SPEC §Toast copy)
- `grep -c "Discard changes" services/admin-frontend/src/pages/Agents/Edit.tsx` = 2 (title + confirm label) — PASS
- `grep -c 'd.loc.includes("model")' services/admin-frontend/src/pages/Agents/Edit.tsx` = 1 — PASS (Phase 6 D-42 verbatim mapping)
- `cd services/admin-frontend && npm run test` = 108 passed (was 64 baseline; 07-13 contributed +21, 07-12 contributed +23 in parallel) — PASS
- `cd services/admin-frontend && npm run build` exits 0 (1592.18 kB JS / 77.83 kB CSS uncompressed; 504.70 kB JS / 11.94 kB CSS gzipped) — PASS

## TDD Gate Compliance

Plan 07-13 has Tasks 1 + 3 with `tdd="true"` and Task 2 with `tdd="false"`. Gate sequence verified for the TDD tasks:

**Task 1 (CustomDropdown + 10 tests):**

1. **RED** — `b1be528` (test commit; 10 failing tests; failed because CustomDropdown.tsx import unresolved before component creation)
2. **GREEN** — `ef83737` (feat commit; component file ships + 10/10 tests pass on first run)
3. **REFACTOR** — not applied; impl matches the plan-spec sketch and didn't need cleanup beyond the post-Task-2 lint fix folded forward.

**Task 2 (5 components + 1 hook; tdd="false" per plan):**

1. No RED gate required (plan declared `tdd="false"`); single GREEN commit `23e9c20`.

**Task 3 (List.tsx + Edit.tsx + 11 tests):**

1. **RED** — `f887201` (test commit; 11 failing tests; failed because List.tsx + Edit.tsx still rendered the 07-07a placeholder copy and the form/dialog/toast wiring didn't exist yet)
2. **GREEN** — `9e014fe` (feat commit; both pages replaced + App.tsx data-router migration + 11/11 tests pass after Rule 1 helper refinement folded into the same commit)
3. **REFACTOR** — not applied; impl matches the plan-spec sketch with the documented App.tsx Rule 3 deviation.

---
*Phase: 07-frontends-user-chat-admin-panel*
*Plan: 13*
*Completed: 2026-05-05*
