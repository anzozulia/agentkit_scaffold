# Phase 7: Frontends — User Chat + Admin Panel — Pattern Map

**Mapped:** 2026-05-05
**Files analyzed:** 70 (user FE: 20; admin FE: 50)
**Analogs found:** 56 / 70 (14 are green-field — no upstream analog)

> **Notes for the planner**
> - Phase 7 is greenfield FE work built from two upstream forks. The "closest existing analog" for most files is an **upstream sample/template file** (referenced by repo path + version SHA pinned at plan-write), NOT a sibling in the in-repo codebase. Where in-repo backend contracts shape the FE call site (REST/WS), the analog is the **Pydantic schema** that defines the wire shape.
> - Phase 1 placeholder files in `services/{user,admin}-frontend/src/` (`App.tsx`, `main.tsx`, `index.css`, `vite-env.d.ts`) are **stubs to be overwritten**, not analogs to copy. They are listed below in `## Modified Files` so the planner knows the overwrite targets.
> - **All upstream-fork excerpts below were captured by the researcher (RESEARCH.md §§1, 2, 3, 5, 9, 10) from upstream HEAD on 2026-05-05.** The researcher confirmed each excerpt verbatim against the canonical source. Where an excerpt shows project-adapted code (e.g., `mergeFrame`, `AGENTKIT_*` consts), it is labelled "ADAPTED" in the heading. Pure upstream copies are labelled "UPSTREAM."
> - Cross-FE pattern reuse for the admin FE is heavy: every page reuses the `apiFetch` wrapper, the QueryClient defaults, the SkeletonRow/EmptyState/ErrorPanel triplet, and (where listing data) the TanStack Table headless pattern. Those are all consolidated in `## Shared Patterns`.

---

## File Classification

### User FE — `services/user-frontend/src/`

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `App.tsx` (overwrite) | Page (root shell) | bidirectional (state branch) | RESEARCH §1 — sketch lines 478-505; upstream `customer-support/frontend/src/App.tsx` | role-match (no upstream pre-chat branching) |
| `main.tsx` (overwrite) | Config (entry) | n/a | upstream `customer-support/frontend/src/main.tsx` | exact |
| `index.css` (overwrite) | Style (Tailwind 3.4) | n/a | upstream `customer-support/frontend/src/index.css` | exact |
| `vite-env.d.ts` (overwrite) | Config (types) | n/a | RESEARCH §8 lines 1542-1553 | exact |
| `vite.config.ts` (modify) | Config | n/a | sibling — already exists, no change needed | exact |
| `tailwind.config.js` (no change) | Config | n/a | sibling — already exists | exact |
| `package.json` (modify) | Config (deps) | n/a | RESEARCH "Standard Stack — User Frontend" | exact |
| `vitest.config.ts` (new) | Config (test) | n/a | RESEARCH §8 lines 1556-1567 | exact |
| `components/PreChatNameScreen.tsx` (new) | Component (form) | writes-only (POST) | RESEARCH §1 lines 540-594 | green-field (no upstream — UFE-NEW) |
| `components/ChatKitPanel.tsx` (new, fork+trim) | Component (panel mount) | bidirectional (WS-like via SDK) | upstream `customer-support/frontend/src/components/ChatKitPanel.tsx` | exact |
| `components/Home.tsx` (new, fork+rewrite) | Page | n/a | upstream `customer-support/frontend/src/components/Home.tsx` | role-match (rewritten to drop CustomerContextPanel) |
| `components/ThemeToggle.tsx` (new, verbatim) | Component | bidirectional (localStorage) | upstream `customer-support/frontend/src/components/ThemeToggle.tsx` | exact |
| `components/BrandMark.tsx` (new) | Component | read-only | RESEARCH §1; UI-SPEC §"Brand mark copy" | green-field |
| `components/ChatKitErrorFallback.tsx` (new) | Component | read-only | UI-SPEC §"Error states"; RESEARCH §1 line 442 | green-field |
| `hooks/useColorScheme.ts` (new, verbatim) | Hook | bidirectional (localStorage) | upstream `customer-support/frontend/src/hooks/useColorScheme.ts` | exact |
| `hooks/useChatSession.ts` (new) | Hook | writes-only (POST) | RESEARCH §1 lines 510-535 | green-field |
| `lib/config.ts` (new, rewrite) | Config (consts) | n/a | upstream `customer-support/frontend/src/lib/config.ts` | role-match (rewritten consts) |
| `lib/uploads.ts` (new, fork+edit) | Util | n/a | upstream `customer-support/frontend/src/lib/uploads.ts` | exact |
| `test/setup.ts` (new) | Test config | n/a | RESEARCH §8 lines 1569-1574 | exact |
| `__tests__/PreChatNameScreen.test.tsx` (new) | Test | n/a | RESEARCH §1 line 613 | green-field |
| `__tests__/ChatKitPanel.test.tsx` (new) | Test | n/a | RESEARCH §1 line 613 | green-field |
| `__tests__/App.test.tsx` (new) | Test | n/a | RESEARCH §1 line 613 | green-field |

### Admin FE — `services/admin-frontend/src/`

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `App.tsx` (overwrite) | Page (router shell) | n/a | upstream `TailAdmin/.../src/App.tsx`; RESEARCH §2 lines 670-705 | exact |
| `main.tsx` (overwrite) | Config (entry) | n/a | upstream `TailAdmin/.../src/main.tsx` | role-match (wrap with QueryClientProvider) |
| `index.css` (overwrite) | Style (Tailwind v4 `@theme`) | n/a | upstream `TailAdmin/.../src/index.css` | exact (verbatim @theme block) |
| `vite-env.d.ts` (overwrite) | Config | n/a | RESEARCH §8 lines 1542-1553 | exact |
| `package.json` (modify) | Config (deps) | n/a | RESEARCH "Standard Stack — Admin Frontend" | exact |
| `vitest.config.ts` (new) | Config (test) | n/a | RESEARCH §8 lines 1556-1567 | exact |
| `lib/apiClient.ts` (new) | Util (fetch wrapper) | bidirectional | RESEARCH §9 lines 1635-1651 | green-field (defines convention) |
| `lib/queryClient.ts` (new) | Config (QueryClient) | n/a | RESEARCH §3 lines 988-1006 | green-field |
| `lib/jwt.ts` (new) | Util | read-only | RESEARCH §9 lines 1681-1687 | green-field |
| `context/SidebarContext.tsx` (new, verbatim) | Provider | bidirectional (state) | upstream `TailAdmin/.../src/context/SidebarContext.tsx` | exact |
| `context/ThemeContext.tsx` (new, verbatim) | Provider | bidirectional (localStorage) | upstream `TailAdmin/.../src/context/ThemeContext.tsx` | exact |
| `layout/AppLayout.tsx` (new, verbatim) | Page (layout) | n/a | upstream `TailAdmin/.../src/layout/AppLayout.tsx` | exact |
| `layout/AppHeader.tsx` (new, fork+edit) | Component (topbar) | n/a | upstream `TailAdmin/.../src/layout/AppHeader.tsx` | role-match (drop Notifications + Search) |
| `layout/AppSidebar.tsx` (new, fork+edit) | Component (sidebar) | n/a | upstream `TailAdmin/.../src/layout/AppSidebar.tsx` | role-match (3 nav items: Dashboard / Conversations / Agents) |
| `layout/Backdrop.tsx` (new, verbatim) | Component | n/a | upstream `TailAdmin/.../src/layout/Backdrop.tsx` | exact |
| `components/auth/SignInForm.tsx` (new, fork+rewrite) | Component (form) | writes-only (POST) | upstream `TailAdmin/.../src/components/auth/SignInForm.tsx`; RESEARCH §9 lines 1583-1620 | role-match |
| `components/auth/ProtectedRoute.tsx` (new) | Component (route guard) | read-only (localStorage) | RESEARCH §9 lines 1657-1675 | green-field |
| `components/form/Input.tsx` (new, verbatim) | Component | n/a | upstream `TailAdmin/.../src/components/form/Input.tsx` | exact |
| `components/form/Label.tsx` (new, verbatim) | Component | n/a | upstream `TailAdmin/.../src/components/form/Label.tsx` | exact |
| `components/form/Select.tsx` (new, verbatim) | Component | n/a | upstream `TailAdmin/.../src/components/form/Select.tsx` | exact |
| `components/ui/Alert.tsx` (new, verbatim) | Component | n/a | upstream `TailAdmin/.../src/components/ui/Alert.tsx` | exact |
| `components/ui/Badge.tsx` (new, verbatim) | Component | n/a | upstream `TailAdmin/.../src/components/ui/Badge.tsx` | exact |
| `components/ui/Button.tsx` (new, verbatim) | Component | n/a | upstream `TailAdmin/.../src/components/ui/Button.tsx` | exact |
| `components/ui/Skeleton.tsx` (new, verbatim) | Component | n/a | upstream `TailAdmin/.../src/components/ui/Skeleton.tsx` | exact |
| `components/common/Breadcrumb.tsx` (new, verbatim) | Component | n/a | upstream `TailAdmin/.../src/components/common/Breadcrumb.tsx` | exact |
| `components/common/ScrollToTop.tsx` (new, verbatim) | Component | n/a | upstream `TailAdmin/.../src/components/common/ScrollToTop.tsx` | exact |
| `components/shared/EmptyState.tsx` (new) | Component | read-only | UI-SPEC §"Empty states" | green-field (TailAdmin Alert pattern as base) |
| `components/shared/ErrorPanel.tsx` (new) | Component (with Retry) | read-only | UI-SPEC §"Error states"; RESEARCH §5 lines 1276 | green-field |
| `components/shared/SkeletonRow.tsx` (new) | Component | n/a | TailAdmin's existing `Skeleton.tsx` | role-match (compose) |
| `components/shared/SkeletonChart.tsx` (new) | Component | n/a | TailAdmin's existing `Skeleton.tsx` | role-match (compose) |
| `components/shared/SkeletonKpi.tsx` (new) | Component | n/a | TailAdmin's existing `Skeleton.tsx` | role-match (compose) |
| `components/shared/Toast.tsx` (new) | Component | read-only | TailAdmin's existing `Alert.tsx`; UI-SPEC §"Toast / inline-success" | role-match |
| `components/shared/ConfirmDialog.tsx` (new) | Component | n/a | TailAdmin's `Modal.tsx` | role-match |
| `pages/AuthPages/SignIn.tsx` (new, fork+edit) | Page | n/a | upstream `TailAdmin/.../src/pages/AuthPages/SignIn.tsx` | role-match |
| `pages/Dashboard/Home.tsx` (new, rewrite as `<DashboardPage>`) | Page | read-only (REST) | sibling: `pages/Conversations/List.tsx` (TanStack Query usage); RESEARCH §5 | role-match |
| `pages/OtherPage/NotFound.tsx` (new, verbatim) | Page | n/a | upstream `TailAdmin/.../src/pages/OtherPage/NotFound.tsx` | exact |
| `components/dashboard/KpiTile.tsx` (new) | Component | read-only | UI-SPEC §"Component Inventory"; RESEARCH §5 | green-field (D-25 colour mapping is novel) |
| `components/dashboard/KpiSparkline.tsx` (new) | Component | read-only | RESEARCH §5 line 1220; sibling `VolumeChart.tsx` Recharts pattern | role-match |
| `components/dashboard/RangeGranularityDropdown.tsx` (new) | Component | bidirectional (URL) | sibling `hooks/useFiltersUrl.ts` | role-match |
| `components/dashboard/VolumeChart.tsx` (new) | Component | read-only | RESEARCH §5 lines 1273-1290 | green-field (Recharts not in TailAdmin) |
| `components/dashboard/LatencyChart.tsx` (new) | Component | read-only | sibling `VolumeChart.tsx` (same Recharts shape, dual Line) | role-match |
| `components/dashboard/ToolUsageChart.tsx` (new) | Component | read-only | sibling `VolumeChart.tsx` (BarChart layout="vertical") | role-match |
| `components/dashboard/DurationHistogram.tsx` (new) | Component | read-only | sibling `VolumeChart.tsx` (BarChart vertical bars) | role-match |
| `pages/Conversations/List.tsx` (new) | Page | read-only (REST) | RESEARCH §6; sibling `pages/Agents/List.tsx` (table pattern) | green-field |
| `pages/Conversations/Detail.tsx` (new) | Page | bidirectional (REST + WS) | RESEARCH §4 lines 1118-1143 | green-field |
| `components/conversations/FilterBar.tsx` (new) | Component (filters) | bidirectional (URL) | RESEARCH §6 lines 1391-1405 | green-field |
| `components/conversations/FilterChip.tsx` (new) | Component | n/a | TailAdmin's `Badge.tsx` (visual base) | role-match |
| `components/conversations/DateRangePicker.tsx` (new) | Component | bidirectional | react-day-picker v9 docs (RESEARCH §"Standard Stack") | green-field |
| `components/conversations/ChatHistoryCard.tsx` (new) | Component (scroll container) | read-only | RESEARCH §4 lines 1037-1083 | green-field |
| `components/conversations/MessageBubble.tsx` (new) | Component | read-only | UI-SPEC §"Component Inventory" — D-31 layout | green-field |
| `components/conversations/AgentNamePill.tsx` (new) | Component | read-only | TailAdmin `Badge.tsx` (visual base) | role-match |
| `components/conversations/JumpToLatestPill.tsx` (new) | Component | n/a | RESEARCH §4 lines 1064-1083 | green-field |
| `components/conversations/ConversationInfoCard.tsx` (new) | Component | read-only | UI-SPEC §"Component Inventory" — D-32 fields | green-field |
| `components/conversations/TurnDetailCard.tsx` (new) | Component | read-only | RESEARCH §4 lines 1118-1143 | green-field |
| `components/conversations/ToolCallCard.tsx` (new) | Component | read-only | RESEARCH §4 lines 1148-1188 | green-field |
| `components/conversations/LiveToggle.tsx` (new) | Component | bidirectional | RESEARCH §4 lines 1088-1107 | green-field |
| `pages/Agents/List.tsx` (new, as `<AgentsListPage>`) | Page | read-only (REST) | sibling `pages/Conversations/List.tsx` (table pattern) | role-match |
| `pages/Agents/Edit.tsx` (new, as `<AgentEditPage>`) | Page | bidirectional (REST PATCH) | RESEARCH §10 lines 1781-1853 | green-field |
| `components/agents/ModelDropdown.tsx` (new) | Component | read-only (REST) | RESEARCH §10 lines 1748-1770 | role-match (TailAdmin Select.tsx as visual base) |
| `components/agents/PromptEditor.tsx` (new) | Component (CodeMirror) | bidirectional (controlled) | RESEARCH §10 lines 1859-1886 | green-field |
| `hooks/useAuth.ts` (new) | Hook | bidirectional (localStorage) | RESEARCH §9 lines 1693-1702 | green-field |
| `hooks/useAvailableModels.ts` (new) | Hook | read-only (REST) | RESEARCH §10 lines 1731-1743 | green-field |
| `hooks/useConversationStream.ts` (new) | Hook (WebSocket) | bidirectional (WS + cache) | RESEARCH §3 lines 815-973 | green-field (Pitfall #15 mitigation) |
| `hooks/useFiltersUrl.ts` (new) | Hook | bidirectional (URL) | RESEARCH §6 lines 1336-1385 | green-field |
| `hooks/useDashboardRange.ts` (new) | Hook | bidirectional (URL) | sibling `useFiltersUrl.ts` | role-match (same `useSearchParams` pattern) |
| `test/setup.ts` (new) | Test config | n/a | RESEARCH §8 lines 1569-1574 | exact |
| `test/mockWebSocket.ts` (new) | Test util | n/a | RESEARCH "Wave 0 Gaps" line 2156 | green-field |
| `test/renderWithQueryClient.tsx` (new) | Test util | n/a | TanStack Query v5 docs; RESEARCH "Wave 0 Gaps" line 2157 | green-field |
| `**/__tests__/*.test.tsx` (~12 files) | Test | n/a | RESEARCH "Validation Architecture" lines 2118-2141 | green-field |

### Backend (Phase 7 amendment — sparkline extension, per RESEARCH §5 D-24)

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `services/backend/app/api/admin/schemas.py` (modify) | Schema | n/a | sibling — `StatsKpis` and `VolumeBuckets` already in this file | exact |
| `services/backend/app/repositories/stats.py` (modify) | Repo (SQL) | read-only | sibling — `StatsRepo.overview()` (existing method) | exact |
| `services/backend/app/api/admin/stats.py` (modify) | Handler | read-only | sibling — `/stats/overview` handler (existing) | exact |
| Backend test — `tests/api/admin/test_stats.py` (modify) | Test | n/a | sibling — existing `/stats/overview` test cases | exact |

### Repo-level (single-file edits)

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `.env.example` (modify) | Config | n/a | sibling — Phase 7 block at lines 80-84 (already pre-staged) | exact |
| `Makefile` (modify) | Automation | n/a | sibling — existing `dev-*` / `lint-*` / `fmt-*` / `test-*` targets per service | exact |
| `services/user-frontend/README.md` (modify) | Docs | n/a | sibling — existing Phase 1 README | exact |
| `services/admin-frontend/README.md` (modify) | Docs | n/a | sibling — existing Phase 1 README | exact |
| `REQUIREMENTS.md` (modify, Wave-N spec amendment) | Docs | n/a | sibling — REQUIREMENTS.md UFE-05 entry | exact |

---

## Pattern Assignments

### USER FE

#### `App.tsx` (Page, bidirectional)

**Analog:** RESEARCH §1 lines 478-505 (project-adapted; upstream `App.tsx` does not have pre-chat branching).

**Imports pattern (UI-FE convention):**
```tsx
import { useState, useCallback } from "react";
import Home from "./components/Home";
import PreChatNameScreen from "./components/PreChatNameScreen";
import { useColorScheme } from "./hooks/useColorScheme";
import { useChatSession } from "./hooks/useChatSession";
```

**Core pattern — pre-chat → ChatKit branch (RESEARCH §1 lines 485-505):**
```tsx
export default function App() {
  const { scheme, setScheme } = useColorScheme();
  const { name, beginSession, expireSession } = useChatSession();

  const handleNameSubmit = useCallback((submittedName: string) => {
    void beginSession(submittedName);  // POST /api/chatkit/session {user_name}
  }, [beginSession]);

  if (name === null) {
    return <PreChatNameScreen onSubmit={handleNameSubmit} scheme={scheme} />;
  }

  return (
    <Home
      scheme={scheme}
      onThemeChange={setScheme}
      onSessionExpired={expireSession}
    />
  );
}
```

**Why this shape:** Single source of truth for "is the user named yet?" — `name === null` is the gate; on 401 from any `/api/chatkit*` request, `expireSession()` resets to `null` and the user re-enters their name (D-21 + UFE-04). Session state lives at the App level so any child can call `onSessionExpired`.

---

#### `components/PreChatNameScreen.tsx` (Component, writes-only)

**Analog:** RESEARCH §1 lines 540-594 (green-field; no upstream — UFE-NEW).

**Core pattern — centered card + validation (RESEARCH §1 lines 547-593):**
```tsx
import { useState } from "react";
import { Bot } from "lucide-react";
import type { ColorScheme } from "../hooks/useColorScheme";

type Props = { onSubmit: (name: string) => void; scheme: ColorScheme };

export default function PreChatNameScreen({ onSubmit, scheme }: Props) {
  const [name, setName] = useState("");
  const trimmed = name.trim();
  const isValid = trimmed.length >= 1 && trimmed.length <= 50;
  // D-21: trim + 1-50 chars; supports Unicode (no ASCII restriction)

  return (
    <main className="min-h-screen flex items-center justify-center bg-slate-100 dark:bg-slate-950 p-4">
      <div className="w-full max-w-md rounded-2xl bg-white dark:bg-slate-900 p-8 shadow-card">
        <div className="flex items-center gap-3 mb-6">
          <Bot className="w-8 h-8 text-sky-500" />
          <h1 className="text-3xl font-semibold">AgentKit</h1>
        </div>
        <h2 className="text-xl font-semibold mb-2">Hi! What should I call you?</h2>
        <form onSubmit={(e) => { e.preventDefault(); if (isValid) onSubmit(trimmed); }}>
          <input
            type="text" value={name} onChange={(e) => setName(e.target.value)}
            maxLength={50} autoFocus
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 px-4 py-3 focus:ring-2 focus:ring-sky-500"
            aria-invalid={!isValid && name.length > 0}
          />
          {!isValid && name.length > 0 && (
            <p className="text-sm text-red-600">Name must be 1–50 characters.</p>
          )}
          <button type="submit" disabled={!isValid}
            className="w-full bg-sky-500 hover:bg-sky-600 disabled:bg-slate-300 text-white font-semibold py-3">
            Continue
          </button>
        </form>
      </div>
    </main>
  );
}
```

**Validation contract:** `trim().length >= 1 && trim().length <= 50`; Unicode-allowed; client-side gate, server re-validates 1-100 char (Phase 4 D-19). Continue button disabled until valid (UI-SPEC "Primary CTAs"). Error string verbatim from UI-SPEC §"Error states": "Name must be 1–50 characters."

---

#### `hooks/useChatSession.ts` (Hook, writes-only)

**Analog:** RESEARCH §1 lines 510-535 (green-field).

**Core pattern — POST + 401 reset (RESEARCH §1 lines 514-535):**
```tsx
import { useState, useCallback } from "react";

export function useChatSession() {
  const [name, setName] = useState<string | null>(null);
  // D-21: ALWAYS show pre-chat. NO sessionStorage cache.

  const beginSession = useCallback(async (submittedName: string) => {
    const res = await fetch("/api/chatkit/session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ user_name: submittedName }),
    });
    if (!res.ok) throw new Error(`Session POST ${res.status}`);
    const { conversation_id } = await res.json() as { conversation_id: string };
    // conversation_id available for telemetry; not surfaced to user (D-13)
    setName(submittedName);
  }, []);

  const expireSession = useCallback(() => setName(null), []);  // 401 path → re-prompt

  return { name, beginSession, expireSession };
}
```

**Wire shape:** POST `/api/chatkit/session` body `{user_name: string}` → response `{conversation_id: string}` + Set-Cookie sliding-1h (Phase 4 D-19; verified `services/backend/app/api/chatkit/router.py` already shipped). Tests mock `fetch` and assert post body.

---

#### `components/ChatKitPanel.tsx` (Component, bidirectional via SDK)

**Analog:** UPSTREAM — `openai/openai-chatkit-advanced-samples/examples/customer-support/frontend/src/components/ChatKitPanel.tsx` (verified RESEARCH §1; pin SHA at fork time per A3).

**Core pattern — `useChatKit` self-hosted (RESEARCH §1 lines 410-447):**
```tsx
const chatkit = useChatKit({
  api: {
    url: AGENTKIT_CHATKIT_API_URL,        // "/api/chatkit"
    domainKey: AGENTKIT_CHATKIT_DOMAIN_KEY,
    uploadStrategy: { type: "two_phase" },  // matches Phase 4 D-04 attachment endpoints
  },
  theme: {
    colorScheme: theme,                    // "light" | "dark"
    color: { grayscale: { hue: 220, tint: 6, shade: theme === "dark" ? -1 : -4 },
             accent: { primary: theme === "dark" ? "#f8fafc" : "#0f172a", level: 1 } },
    radius: "round",
  },
  startScreen: { greeting, prompts: [] },  // D-13 pure messaging — no starter prompts
  composer: {
    placeholder: "Ask a question…",
    attachments: {
      enabled: true,
      maxSize: MAX_UPLOAD_BYTES,           // 25 * 1024 * 1024 (Phase 4 D-08)
      accept: { "image/*": [".png", ".jpg", ".jpeg", ".webp"], "application/pdf": [".pdf"] },
    },
    dictation: { enabled: false },
  },
  threadItemActions: { feedback: false },
  onError: ({ error }) => { console.error("ChatKit error", error); },
});

return <ChatKit control={chatkit.control} className="block h-full w-full" />;
```

**Edits to upstream sample (RESEARCH §1 line 370 table):**
1. Drop `customer_profile/update` widget effect (no customer-context panel in v1).
2. Drop `widgets.onAction` (we have no custom widgets).
3. Set `startScreen.prompts: []` (D-13 — no starter prompts).
4. Add `application/pdf` to `composer.attachments.accept` (Phase 4 D-08).
5. `threadItemActions.feedback: false` (out of scope for v1; v2 / FUT-02).

**Pitfall guard:** Don't over-memoize `useChatKit` options — sample uses callback refs (`chatkitRef.current = chatkit`) instead of dependency arrays. Re-creating options on every render still works because the panel reads them once on mount (RESEARCH "Pitfall A" lines 1932-1937).

---

#### `components/Home.tsx` (Page, fork+rewrite)

**Analog:** UPSTREAM — `customer-support/frontend/src/components/Home.tsx`. **Rewrite to drop `<CustomerContextPanel>` and just render `<ChatKitPanel>` centered, with theme toggle in a small header** (RESEARCH §1 line 375 disposition table).

---

#### `hooks/useColorScheme.ts` and `components/ThemeToggle.tsx` (verbatim from sample)

**Analog:** UPSTREAM — `customer-support/frontend/src/hooks/useColorScheme.ts` and `customer-support/frontend/src/components/ThemeToggle.tsx`. **Keep verbatim** (RESEARCH §1 line 372-373). Theme persistence to `localStorage` is sample-driven (D-06).

---

#### `lib/uploads.ts` and `lib/config.ts`

**Analog:** UPSTREAM — `customer-support/frontend/src/lib/uploads.ts` and `lib/config.ts`. Edits per RESEARCH §1 line 374:

- `uploads.ts`: `MAX_UPLOAD_BYTES = 25 * 1024 * 1024` (Phase 4 D-08); add `application/pdf` to `IMAGE_ATTACHMENT_ACCEPT`.
- `config.ts`: rename `SUPPORT_*` consts to `AGENTKIT_*`; drop `SUPPORT_GREETINGS` and `SUPPORT_STARTER_PROMPTS`; env vars `import.meta.env.VITE_BACKEND_URL` + `VITE_CHATKIT_DOMAIN_KEY` (already in `.env.example` lines 80-84).

---

#### `components/BrandMark.tsx` (green-field)

**Pattern (UI-SPEC §"Brand mark copy"):**
```tsx
import { Bot } from "lucide-react";
export default function BrandMark({ size = "sm" }: { size?: "sm" | "lg" }) {
  const iconClass = size === "lg" ? "w-8 h-8" : "w-5 h-5";
  const textClass = size === "lg" ? "text-3xl font-semibold" : "text-base font-semibold";
  return (
    <div className="flex items-center gap-2">
      <Bot className={`${iconClass} text-sky-500`} aria-hidden />
      <span className={textClass}>AgentKit</span>
    </div>
  );
}
```

**Constraint:** Wordmark string `AgentKit` MUST match the admin FE's `<BrandMark>` byte-for-byte (UI-SPEC §"Cross-FE consistency check"). Icon is `lucide:Bot`. Same pattern reproduced in admin FE (different file path; both FEs visually independent per D-08).

---

#### `components/ChatKitErrorFallback.tsx` (green-field)

**Analog:** UI-SPEC §"Error states" — "ChatKit panel `onError` (POL-04 grounding)" entry. Pattern: inline notice with destructive accent (red-600), `lucide:AlertCircle` icon, copy verbatim from UI-SPEC: "**Something went wrong.**" + "Please try again or refresh the page." Phase 7 lays markup; Phase 8 POL-04 polishes copy and animation.

---

### ADMIN FE

#### `App.tsx` (Page, router shell)

**Analog:** UPSTREAM — `TailAdmin/.../src/App.tsx`. Augmented per RESEARCH §2 lines 670-705.

**Core pattern (RESEARCH §2):**
```tsx
import { BrowserRouter as Router, Routes, Route } from "react-router";
import AppLayout from "./layout/AppLayout";
import { ScrollToTop } from "./components/common/ScrollToTop";
import ProtectedRoute from "./components/auth/ProtectedRoute";
import SignIn from "./pages/AuthPages/SignIn";
import Dashboard from "./pages/Dashboard/Home";
import ConversationsList from "./pages/Conversations/List";
import ConversationDetail from "./pages/Conversations/Detail";
import AgentsList from "./pages/Agents/List";
import AgentEdit from "./pages/Agents/Edit";
import NotFound from "./pages/OtherPage/NotFound";

export default function App() {
  return (
    <Router>
      <ScrollToTop />
      <Routes>
        <Route path="/login" element={<SignIn />} />
        <Route element={<ProtectedRoute><AppLayout /></ProtectedRoute>}>
          <Route index element={<Dashboard />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/conversations" element={<ConversationsList />} />
          <Route path="/conversations/:id" element={<ConversationDetail />} />
          <Route path="/agents" element={<AgentsList />} />
          <Route path="/agents/:key" element={<AgentEdit />} />
        </Route>
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Router>
  );
}
```

**Critical:** Imports from `react-router`, NOT `react-router-dom` (RR v7 unified them; RESEARCH "State of the Art" line 2013).

---

#### `main.tsx` (Config, entry)

**Analog:** UPSTREAM — `TailAdmin/.../src/main.tsx`. **Wrap with `<QueryClientProvider>` + `<ThemeProvider>` + `<SidebarProvider>`** (RESEARCH §2 line 717).

```tsx
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { QueryClientProvider } from "@tanstack/react-query";
import { ReactQueryDevtools } from "@tanstack/react-query-devtools";
import { queryClient } from "./lib/queryClient";
import { ThemeProvider } from "./context/ThemeContext";
import { SidebarProvider } from "./context/SidebarContext";
import App from "./App";
import "./index.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <SidebarProvider>
          <App />
        </SidebarProvider>
      </ThemeProvider>
      <ReactQueryDevtools initialIsOpen={false} />
    </QueryClientProvider>
  </StrictMode>,
);
```

---

#### `lib/apiClient.ts` (Util, fetch wrapper) — **CROSS-FILE PATTERN**

**Analog:** RESEARCH §9 lines 1635-1651 (green-field; defines convention used by every other admin REST call).

**Core pattern:**
```tsx
export async function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  const jwt = localStorage.getItem("jwt");
  const res = await fetch(`${import.meta.env.VITE_BACKEND_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(jwt ? { Authorization: `Bearer ${jwt}` } : {}),
      ...init?.headers,
    },
  });
  if (res.status === 401) {
    localStorage.removeItem("jwt");
    window.location.href = `/login?redirect=${encodeURIComponent(window.location.pathname)}`;
  }
  return res;
}
```

**Convention enforced project-wide:** Every admin FE REST call goes through `apiFetch`. The ONE exception is the Login form's pre-auth POST (no JWT yet to send). This is enforceable via lint rule (RESEARCH "Phase 7 security checklist" item 4: "no raw `fetch` outside `apiFetch.ts` and the Login form's pre-auth POST").

---

#### `lib/queryClient.ts` (Config) — **CROSS-FILE PATTERN**

**Analog:** RESEARCH §3 lines 988-1006 (green-field).

```tsx
import { QueryClient } from "@tanstack/react-query";

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,                // List/aggregate queries (Conversations list, Stats overview)
      gcTime: 5 * 60_000,
      retry: 2,
      refetchOnWindowFocus: false,
    },
  },
});
```

**Per-query overrides (D-27, applied at the `useQuery` site, not in the client):**
- `["conversation", id]` → `staleTime: 0` (WS owns cache; refetch on mount).
- `["agents", "models"]` → `staleTime: Infinity` (static for the session per Phase 6 D-44).
- `["stats", "overview", range]` → `staleTime: 30_000` (default).

---

#### `lib/jwt.ts` (Util, read-only)

**Analog:** RESEARCH §9 lines 1681-1687.

```tsx
export function decodeJwt(token: string): { sub?: string; exp?: number; iat?: number } | null {
  try {
    const [, payloadB64] = token.split(".");
    const json = atob(payloadB64.replace(/-/g, "+").replace(/_/g, "/"));
    return JSON.parse(json);
  } catch { return null; }
}
```

**Constraint:** **No signature verification client-side.** Backend is authoritative (Phase 3 D-09). Used only for proactive expiry redirect in `<ProtectedRoute>`.

---

#### `components/auth/ProtectedRoute.tsx` (Component)

**Analog:** RESEARCH §9 lines 1657-1675 (green-field).

```tsx
import { Navigate, useLocation } from "react-router";
import { decodeJwt } from "../../lib/jwt";

export default function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const location = useLocation();
  const jwt = localStorage.getItem("jwt");
  if (!jwt) return <Navigate to={`/login?redirect=${encodeURIComponent(location.pathname)}`} replace />;
  const payload = decodeJwt(jwt);
  if (payload && payload.exp && payload.exp * 1000 < Date.now()) {
    localStorage.removeItem("jwt");
    return <Navigate to={`/login?redirect=${encodeURIComponent(location.pathname)}`} replace />;
  }
  return <>{children}</>;
}
```

---

#### `components/auth/SignInForm.tsx` (Component, fork+rewrite)

**Analog:** UPSTREAM — `TailAdmin/.../src/components/auth/SignInForm.tsx` (visual). Rewritten body per RESEARCH §9 lines 1583-1620.

**Core pattern (rewritten):**
```tsx
const schema = z.object({
  email: z.string().email("Enter a valid email"),
  password: z.string().min(1, "Password required"),
});

function SignInForm() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const redirectRaw = searchParams.get("redirect") ?? "/dashboard";
  // SECURITY: open-redirect mitigation (RESEARCH §"Security Domain" line 2197)
  const redirect = (redirectRaw.startsWith("/") && !redirectRaw.startsWith("//")) ? redirectRaw : "/dashboard";

  const form = useForm<FormData>({ resolver: zodResolver(schema) });
  const [serverError, setServerError] = useState<string | null>(null);

  const onSubmit = async (data: FormData) => {
    setServerError(null);
    // pre-auth: NO apiFetch wrapper (no JWT yet); raw fetch is the convention exception
    const res = await fetch(`${import.meta.env.VITE_BACKEND_URL}/api/admin/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    if (res.status === 401) { setServerError("Wrong email or password."); return; }
    if (!res.ok) { setServerError("We couldn't reach the server. Try again."); return; }
    const { access_token } = await res.json() as { access_token: string };
    localStorage.setItem("jwt", access_token);
    navigate(redirect);
  };
  // ... render Inputs from components/form/Input.tsx + error messages + Sign in button
}
```

**Wire shape (Phase 3 D-10):** POST `/api/admin/auth/login` body `{email, password}` → 200 `{access_token: string}` / 401 invalid creds. Verified by reading `services/backend/app/api/admin/auth.py` (already shipped).

---

#### `hooks/useConversationStream.ts` (Hook, WebSocket — Pitfall #15 mitigation)

**Analog:** RESEARCH §3 lines 815-973 (green-field; load-bearing per ROADMAP research flag).

**Core pattern — connect + onmessage + reconnect (RESEARCH §3 lines 837-908):**
```tsx
import { useEffect, useRef } from "react";
import { useQueryClient } from "@tanstack/react-query";

export function useConversationStream(conversationId: string, enabled: boolean): void {
  const queryClient = useQueryClient();
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectAttemptRef = useRef(0);
  const reconnectTimerRef = useRef<number | null>(null);

  useEffect(() => {
    if (!enabled) return;
    let cancelled = false;

    const connect = () => {
      if (cancelled) return;
      const jwt = localStorage.getItem("jwt");
      if (!jwt) return;

      // Phase 6 D-46 subprotocol auth — `Bearer.<jwt>` (NOT `Bearer <jwt>` with space)
      const url = `${import.meta.env.VITE_BACKEND_URL.replace(/^http/, "ws")}/api/admin/ws/conversations/${conversationId}`;
      const ws = new WebSocket(url, [`Bearer.${jwt}`]);
      wsRef.current = ws;

      ws.onopen = () => { reconnectAttemptRef.current = 0; };

      ws.onmessage = (ev) => {
        const frame: WsFrame = JSON.parse(ev.data);
        if (frame.type === "ping") return;
        if (frame.type === "snapshot") {
          // SNAPSHOT REPLACES (D-35)
          queryClient.setQueryData(["conversation", conversationId], frame.data);
          return;
        }
        // LIVE EVENT — deep-merge (preserves snapshot semantics)
        queryClient.setQueryData(["conversation", conversationId], (old) => {
          if (!old) return old;  // snapshot hasn't arrived yet — drop event
          return mergeFrame(old, frame);
        });
      };

      ws.onclose = () => {
        if (cancelled) return;
        wsRef.current = null;
        scheduleReconnect();
      };

      ws.onerror = (e) => { console.error("[ws] error", e); };
    };

    const scheduleReconnect = () => {
      if (cancelled) return;
      const attempt = reconnectAttemptRef.current;
      const delayMs = Math.min(30_000, 1_000 * 2 ** attempt);  // 1s, 2s, 4s, …, cap 30s
      console.log(`[ws] reconnect attempt ${attempt + 1} in ${delayMs}ms`);
      reconnectTimerRef.current = window.setTimeout(() => {
        reconnectAttemptRef.current += 1;
        connect();
      }, delayMs);
    };

    connect();

    return () => {
      cancelled = true;
      if (reconnectTimerRef.current !== null) window.clearTimeout(reconnectTimerRef.current);
      wsRef.current?.close();
    };
  }, [conversationId, enabled, queryClient]);
}
```

**Pure merge function (RESEARCH §3 lines 911-972; fully testable as a unit):**
```tsx
function mergeFrame(cached: ConversationDetailResponse, frame: NonSnapshotFrame): ConversationDetailResponse {
  switch (frame.type) {
    case "turn_started": {
      const exists = cached.turns.some((t) => t.id === frame.data.turn_id);
      if (exists) return cached;
      return { ...cached, turns: [...cached.turns, /* new turn */] };
    }
    case "turn_completed":
      return { ...cached, turns: cached.turns.map((t) =>
        t.id === frame.data.turn_id ? { ...t, completed_at: frame.data.completed_at, /* timings + tokens */ } : t) };
    case "tool_call_started":
      return { ...cached, turns: cached.turns.map((t) =>
        t.id === frame.data.turn_id ? { ...t, tool_calls: [...t.tool_calls, /* new tc */] } : t) };
    case "tool_call_completed":
      return { ...cached, turns: cached.turns.map((t) =>
        t.id === frame.data.turn_id ? {
          ...t, tool_calls: t.tool_calls.map((tc) =>
            tc.id === frame.data.tool_call_id
              ? { ...tc, completed_at: frame.data.completed_at, result: frame.data.result, error: frame.data.error }
              : tc) } : t) };
    case "handoff": return cached;  // no cache shape change; agent_name pill on the next turn already communicates it
  }
}
```

**Hard invariants (RESEARCH §3 "Invariants" lines 805-812):**
1. WS handler ONLY writes via `queryClient.setQueryData(['conversation', id], merger)`. NEVER `useState`. NEVER a parallel store.
2. WebSocket instance lives in `useRef`. Strict-mode-safe via `useEffect` cleanup.
3. Snapshot frame REPLACES cache (D-35).
4. Live event frames DEEP-MERGE (turn id / tool_call id matching).
5. Reconnect is silent (D-11) — hook returns NO state.

**Anti-pitfalls (RESEARCH "Pitfalls B/C/D"):**
- **Pitfall B:** Backend MUST echo back the EXACT subprotocol string (Phase 6 D-46 verified). Test asserts `new WebSocket` constructor's second arg is `[\`Bearer.${jwt}\`]`.
- **Pitfall C:** TanStack Query's `staleTime: 0` for `['conversation', id]` prevents refetch races with WS handler.
- **Pitfall D:** Strict Mode double-mount → `cancelled` flag + `wsRef.current?.close()` in cleanup.

---

#### `hooks/useFiltersUrl.ts` (Hook, bidirectional URL state) — **REUSABLE**

**Analog:** RESEARCH §6 lines 1336-1385 (green-field).

```tsx
import { useSearchParams } from "react-router";

type Filters = {
  from: string | null; to: string | null;
  status: "active" | "ended" | null;
  agent: string | null; has_tool_calls: boolean | null;
  user_name: string | null; page: number; page_size: number;
};

export function useFiltersUrl() {
  const [params, setParams] = useSearchParams();
  const filters: Filters = {
    from: params.get("from"), to: params.get("to"),
    status: (params.get("status") as Filters["status"]) ?? null,
    agent: params.get("agent"),
    has_tool_calls: params.get("has_tool_calls") === "true" ? true
                  : params.get("has_tool_calls") === "false" ? false : null,
    user_name: params.get("user_name"),
    page: Number(params.get("page") ?? 1),
    page_size: Number(params.get("page_size") ?? 50),
  };
  const setFilter = <K extends keyof Filters>(key: K, value: Filters[K]) => {
    const next = new URLSearchParams(params);
    if (value === null || value === "" || value === undefined) next.delete(key);
    else next.set(key, String(value));
    next.set("page", "1");  // any filter change resets pagination
    setParams(next);
  };
  return { filters, setFilter, clearFilter: (k: keyof Filters) => setFilter(k, null) };
}
```

**Wire mapping (Phase 6 D-27):** Direct passthrough — `filters` object → `?from=...&to=...&status=active&has_tool_calls=true&agent=TriageAgent&user_name=alice&page=1&page_size=50`. Verified by reading `services/backend/app/api/admin/conversations.py` already shipped.

**Reuse:** `hooks/useDashboardRange.ts` follows the same pattern with `?range&granularity&from&to` keys (Phase 6 D-31).

---

#### `pages/Conversations/Detail.tsx` (Page, bidirectional)

**Analog:** RESEARCH §4 lines 1118-1143 (green-field).

**Core pattern — two-card layout + right-pane swap (D-09):**
```tsx
type RightPaneView = { type: "overview" } | { type: "turn"; turnId: string };

function ConversationDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data: conversation } = useQuery({
    queryKey: ["conversation", id],
    queryFn: () => apiFetch(`/api/admin/conversations/${id}`).then(r => r.json()),
    staleTime: 0,  // D-27 — WS owns cache; we want refetch on mount
  });
  const [live, setLive] = useState<boolean>(() => conversation?.conversation.status === "active");
  useConversationStream(id!, live);
  const [rightPane, setRightPane] = useState<RightPaneView>({ type: "overview" });

  return (
    <div className="grid grid-cols-1 lg:grid-cols-[1fr_400px] gap-6 h-full">
      <ChatHistoryCard
        turns={conversation?.turns ?? []}
        items={conversation?.chatkit_items ?? []}
        onAiTurnClick={(turnId) => setRightPane({ type: "turn", turnId })}
      />
      {rightPane.type === "overview" ? (
        <ConversationInfoCard conversation={conversation?.conversation} />
      ) : (
        <TurnDetailCard
          turn={conversation?.turns.find((t) => t.id === rightPane.turnId)!}
          onBack={() => setRightPane({ type: "overview" })}
        />
      )}
    </div>
  );
}
```

**Wire shape — `ConversationDetailResponse` (verified `services/backend/app/api/admin/schemas.py` lines 138-147):**
```python
class ConversationDetailResponse(BaseModel):
    conversation: ConversationSummary
    turns: list[TurnDetail]
    chatkit_items: list[ChatKitItemSummary]
```

---

#### `components/conversations/ChatHistoryCard.tsx` (Component, scroll container)

**Analog:** RESEARCH §4 lines 1037-1083.

**Core pattern — IntersectionObserver for auto-scroll + jump-to-latest:**
```tsx
function ChatHistoryCard({ turns, items, onAiTurnClick }: Props) {
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const bottomAnchorRef = useRef<HTMLDivElement>(null);
  const [isAtBottom, setIsAtBottom] = useState(true);

  useEffect(() => {
    const anchor = bottomAnchorRef.current;
    if (!anchor) return;
    const observer = new IntersectionObserver(
      ([entry]) => setIsAtBottom(entry.isIntersecting),
      { root: scrollContainerRef.current, threshold: 0, rootMargin: "100px" },
    );
    observer.observe(anchor);
    return () => observer.disconnect();
  }, []);

  // Auto-scroll on new turn ONLY if user is at bottom
  const turnCountRef = useRef(turns.length);
  useEffect(() => {
    if (turns.length > turnCountRef.current && isAtBottom && bottomAnchorRef.current) {
      bottomAnchorRef.current.scrollIntoView({ behavior: "smooth" });
    }
    turnCountRef.current = turns.length;
  }, [turns.length, isAtBottom]);

  return (
    <div className="relative flex-1 overflow-hidden">
      <div ref={scrollContainerRef} className="h-full overflow-y-auto px-4 py-6">
        {/* render turns + items, sorted by their respective timestamps */}
        <div ref={bottomAnchorRef} className="h-1" />
      </div>
      {!isAtBottom && <JumpToLatestPill onClick={() => bottomAnchorRef.current?.scrollIntoView({ behavior: "smooth" })} />}
    </div>
  );
}
```

---

#### `components/conversations/ToolCallCard.tsx` (Component, collapsible)

**Analog:** RESEARCH §4 lines 1148-1188.

```tsx
function ToolCallCard({ toolCall }: { toolCall: ToolCallDetail }) {
  const [expanded, setExpanded] = useState(false);
  const hasError = toolCall.error !== null;
  return (
    <div className={clsx("rounded-lg border", hasError ? "border-error-500" : "border-gray-200")}>
      <button onClick={() => setExpanded((v) => !v)}
        className="flex w-full items-center justify-between px-4 py-3">
        <span className="font-medium">{toolCall.tool_name}</span>
        <span className="text-xs text-gray-500 tabular-nums">{toolCall.duration_ms}ms</span>
        <Badge variant={hasError ? "error" : "success"}>{hasError ? "Error" : "Success"}</Badge>
      </button>
      {expanded && (
        <div className="border-t px-4 py-3 space-y-3">
          <div>
            <div className="text-xs font-semibold text-gray-500 mb-1">Args</div>
            <pre className="text-xs font-mono bg-gray-50 dark:bg-gray-900 p-2 rounded overflow-auto">
              {JSON.stringify(toolCall.args, null, 2)}
            </pre>
          </div>
          {/* … same for result + error … */}
        </div>
      )}
    </div>
  );
}
```

**JSON rendering:** Plain `<pre>` text (RESEARCH §4 line 1190 + Security V10/V13). NOT `react-json-view` (2MB bundle hit; not justified for v1).

---

#### `components/conversations/LiveToggle.tsx` (Component)

**Analog:** RESEARCH §4 lines 1088-1107.

```tsx
function LiveToggle({ status, value, onChange }: {
  status: "active" | "ended"; value: boolean; onChange: (next: boolean) => void;
}) {
  const disabled = status === "ended";
  return (
    <button role="switch" aria-checked={value} disabled={disabled}
      title={disabled ? "Conversation ended — no live updates" : undefined}
      onClick={() => onChange(!value)}>
      <span>Live</span>
      <span className={value ? "bg-success-500" : "bg-gray-300"} />
    </button>
  );
}
```

**D-10 contract:** `disabled={status === "ended"}` with tooltip; toggle starts ON for active conversations on mount (initialized from `conversation.status` in the parent page).

---

#### `pages/Agents/Edit.tsx` (Page, bidirectional)

**Analog:** RESEARCH §10 lines 1781-1853 (green-field).

**Core pattern — useForm + useMutation + useBlocker:**
```tsx
function AgentEdit() {
  const { key } = useParams<{ key: string }>();
  const { data: agent } = useQuery({ queryKey: ["agents", key], queryFn: () => apiFetch(`/api/admin/agents/${key}`).then(r => r.json()) });
  const queryClient = useQueryClient();
  const form = useForm<FormData>({
    resolver: zodResolver(z.object({ model: z.string(), instructions: z.string().min(1) })),
    defaultValues: agent ? { model: agent.model, instructions: agent.instructions } : undefined,
  });
  const isDirty = form.formState.isDirty;

  const blocker = useBlocker(isDirty);  // D-19 nav-away guard — A2 verify shape at plan-write

  const mutation = useMutation({
    mutationFn: async (data: FormData) => {
      const res = await apiFetch(`/api/admin/agents/${key}`, { method: "PATCH", body: JSON.stringify(data) });
      if (res.status === 422) {
        const detail = await res.json();
        // Phase 6 D-42: detail = [{loc, msg, type}]
        const modelErr = detail.detail.find((d: { loc: string[] }) => d.loc.includes("model"));
        if (modelErr) form.setError("model", { type: "server", message: modelErr.msg });
        throw new Error("Validation failed");
      }
      if (!res.ok) throw new Error("Save failed");
      return res.json();
    },
    onSuccess: (updated) => {
      queryClient.setQueryData(["agents", key], updated);
      queryClient.invalidateQueries({ queryKey: ["agents"] });
      form.reset(updated);  // clears isDirty
      showToast({ variant: "success",
        message: `${updated.display_name} updated. New instructions apply on the next user message.` });
    },
  });

  return (
    <form onSubmit={form.handleSubmit((d) => mutation.mutate(d))}>
      <ModelDropdown
        value={form.watch("model")}
        onChange={(v) => form.setValue("model", v, { shouldDirty: true })}
        error={form.formState.errors.model?.message}
      />
      <PromptEditor
        value={form.watch("instructions")}
        onChange={(v) => form.setValue("instructions", v, { shouldDirty: true })}
      />
      <button type="submit" disabled={!isDirty || mutation.isPending}
        className="bg-brand-500 hover:bg-brand-600 disabled:bg-gray-200">
        {mutation.isPending ? "Saving…" : "Save changes"}
      </button>
      {blocker.state === "blocked" && (
        <ConfirmDialog
          title="Discard changes?"
          body={`Your edits to ${agent?.display_name} will be lost.`}
          confirmLabel="Discard changes"
          onConfirm={() => blocker.proceed?.()}
          onCancel={() => blocker.reset?.()}
        />
      )}
    </form>
  );
}
```

**Wire shapes (verified `services/backend/app/api/admin/schemas.py` lines 187-209):**
- GET `/api/admin/agents/{key}` → `AgentConfigResponse {key, display_name, role, model, instructions, updated_at, updated_by_admin_id}`.
- PATCH `/api/admin/agents/{key}` body `{model?, instructions?}` → updated `AgentConfigResponse` / 422 with `detail = [{loc: ["body","model"], msg, type}]`.

**Toast copy verbatim (UI-SPEC §"Toast / inline-success"):** `"{agentDisplayName} updated. New instructions apply on the next user message."` — references AGNT-05 / Phase 6 D-42 no-restart guarantee.

---

#### `components/agents/PromptEditor.tsx` (Component, CodeMirror 6)

**Analog:** RESEARCH §10 lines 1859-1886.

```tsx
import CodeMirror from "@uiw/react-codemirror";
import { markdown } from "@codemirror/lang-markdown";
import { EditorView } from "@codemirror/view";

const cmTheme = EditorView.theme({
  "&": { fontSize: "14px", fontFamily: "ui-monospace, monospace" },
});

function PromptEditor({ value, onChange }: Props) {
  return (
    <CodeMirror
      value={value} height="320px"
      extensions={[markdown(), cmTheme]}
      basicSetup={{
        lineNumbers: true, highlightActiveLine: true, foldGutter: false,
        bracketMatching: true, autocompletion: false,
      }}
      onChange={(v) => onChange(v)}
      indentWithTab={false}
    />
  );
}
```

**Constraints (D-17):** Line numbers ON. Word-wrap ON (CodeMirror default for markdown). No tabs (insert spaces). NO `autocompletion` (out of scope; visual noise).

---

#### `components/agents/ModelDropdown.tsx` (Component)

**Analog:** RESEARCH §10 lines 1748-1770; visual base = `components/form/Select.tsx` (verbatim TailAdmin).

```tsx
function ModelDropdown({ value, onChange, error }: Props) {
  const { data, isLoading, isError } = useAvailableModels();
  if (isLoading) return <Skeleton />;
  if (isError || !data) return <ErrorPanel onRetry={...} />;
  return (
    <div>
      <Label htmlFor="model">Model</Label>
      <Select value={value} onChange={(e) => onChange(e.target.value)}
        className={clsx(error && "border-error-500")}>
        {data.available_models.map((m) => <option key={m} value={m}>{m}</option>)}
      </Select>
      {error && <p className="text-sm text-error-500 mt-1">{error}</p>}
    </div>
  );
}
```

**Wire shape (Phase 6 D-44 — verified):** `useAvailableModels()` calls `GET /api/admin/agents/models` → `{available_models: string[]}`; `staleTime: Infinity` (`app.state.available_models` is set at backend startup, static for the session).

---

#### Dashboard chart components (Recharts)

**Analog:** RESEARCH §5 lines 1273-1290.

**Common pattern — every chart panel handles loading/empty/error states + fixed-height wrapper to avoid Pitfall H:**
```tsx
function VolumeChart({ data, isLoading, error, onRetry }: Props) {
  if (isLoading) return <SkeletonChart />;
  if (error) return <ErrorPanel onRetry={onRetry} message="Couldn't load this chart." />;
  if (data.buckets.length === 0) return <EmptyState message="No data in this range." />;
  return (
    <div className="h-[300px]">  {/* fixed height — Pitfall H mitigation */}
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data.buckets} margin={{ top: 16, right: 16, bottom: 8, left: 8 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="var(--color-gray-200)" />
          <XAxis dataKey="t" tickFormatter={(t) => formatTick(t, granularity)} />
          <YAxis allowDecimals={false} />
          <Tooltip />
          <Line type="monotone" dataKey="count" stroke="#465FFF" strokeWidth={2} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
```

**Per-chart variants (UI-SPEC §"Chart palette"):**
- `VolumeChart`: single `<Line>` stroke `#465FFF` (brand-500).
- `LatencyChart`: two `<Line>` — p50 stroke `#0EA5E9` solid 2px; p95 stroke `#7C3AED` `strokeDasharray="5 5"` 1.5px.
- `ToolUsageChart`: `<BarChart layout="vertical">` with two `<Bar stackId="usage">` — success `#12B76A`, error `#F04438`.
- `DurationHistogram`: `<BarChart>` vertical bars stroke `#465FFF`.

---

#### `components/dashboard/KpiTile.tsx` and `KpiSparkline.tsx`

**Analog:** UI-SPEC §"Component Inventory" + RESEARCH §5 D-25 colour mapping (green-field — D-25 mapping is novel).

**D-25 colour rule (UI-SPEC §"Color"; CONTEXT.md D-25 verbatim):**
```tsx
const DELTA_COLOR_RULE = {
  total_conversations:           "good",   // ↑ green
  total_messages:                "good",
  avg_messages_per_conversation: "neutral",// ↑ grey (ambiguous)
  avg_duration_ms:               "neutral",
  p50_turn_latency_ms:           "bad",   // ↑ red
  p95_turn_latency_ms:           "bad",
} as const;

function deltaColorFor(metric: keyof typeof DELTA_COLOR_RULE, deltaPct: number | null): string {
  if (deltaPct === null) return "text-gray-500";  // "—"
  const direction = DELTA_COLOR_RULE[metric];
  const isUp = deltaPct > 0;
  if (direction === "good") return isUp ? "text-success-500" : "text-error-500";
  if (direction === "bad")  return isUp ? "text-error-500" : "text-success-500";
  return "text-gray-500";  // neutral
}
```

**Sparkline rendering (D-24 + RESEARCH §5 line 1220):** `<LineChart>` no axes, no grid; stroke colour follows `deltaColorFor(metric, deltaPct)`. When sparkline data unavailable for the metric, render only `(current value + delta arrow + "vs prev: X" subtext)` with no sparkline (graceful degradation if backend extension is scoped down).

---

### Backend amendment — `kpi_sparklines` extension (Phase 7 plan precedes Dashboard plan)

**Analog:** sibling `services/backend/app/api/admin/schemas.py` (`StatsKpis`, `VolumeBuckets`); sibling `services/backend/app/repositories/stats.py` (`StatsRepo.overview()`); sibling `services/backend/app/api/admin/stats.py` (handler).

**Schema additive change (RESEARCH §5 lines 1252-1261):**
```python
# In StatsOverviewResponse
class KpiSparklines(BaseModel):
    model_config = ConfigDict(extra="forbid")
    total_conversations: list[VolumeBucket]
    total_messages: list[VolumeBucket]
    avg_messages_per_conversation: list[VolumeBucket]
    avg_duration_ms: list[VolumeBucket]
    p50_turn_latency_ms: list[VolumeBucket]
    p95_turn_latency_ms: list[VolumeBucket]

class StatsOverviewResponse(BaseModel):
    # ... existing fields ...
    kpi_sparklines: KpiSparklines  # NEW
```

**Backend cost (RESEARCH §5 line 1263 + Assumption A7):** ~6 SQL queries in `StatsRepo.overview()`. Three derivable from existing volume series (cumulative or per-bucket). Three need `percentile_cont` per bucket. Stand-alone Phase 7 backend plan (~6 tasks); lands BEFORE the Dashboard plan in the admin-FE wave.

**Test analog:** existing `services/backend/tests/api/admin/test_stats.py` Phase 6 cases — extend with `kpi_sparklines` shape assertions.

---

## Shared Patterns

These cross-cutting patterns apply to multiple files; each plan's tasks should reference the source by file path.

### Authentication (admin FE) — `apiFetch` wrapper

**Source:** `services/admin-frontend/src/lib/apiClient.ts` (NEW; defined in **Pattern Assignments → `lib/apiClient.ts`** above).

**Apply to:** EVERY admin REST call site EXCEPT `<SignInForm>` pre-auth POST. Lint rule: forbid raw `fetch` outside `apiClient.ts` and `SignInForm.tsx`.

**Excerpt:** see Pattern Assignments → `lib/apiClient.ts`.

---

### TanStack Query setup (admin FE)

**Source:** `services/admin-frontend/src/lib/queryClient.ts` (NEW).

**Apply to:** Every admin page that uses `useQuery` or `useMutation`.

**Per-query overrides (D-27 — applied at the call site):**
| Query Key | `staleTime` | Rationale |
|-----------|-------------|-----------|
| `["conversation", id]` | `0` | WS owns the cache; we want refetch on remount but no background refetch races (Pitfall C) |
| `["agents", "models"]` | `Infinity` | `app.state.available_models` is loaded at backend startup — static for the session |
| `["stats", "overview", range]` | `30_000` (default) | Default for list/aggregate queries |
| `["conversations", filtersJSON]` | `30_000` (default) | List query; refetches on filter change |
| `["agents"]` | `30_000` (default) | List query; 4 rows |
| `["agents", key]` | `30_000` (default) | Detail query for edit page |

---

### Loading + empty + error states (admin FE)

**Source — composable triplet:**
- `services/admin-frontend/src/components/shared/SkeletonRow.tsx` / `SkeletonChart.tsx` / `SkeletonKpi.tsx` (NEW; compose TailAdmin's `Skeleton.tsx`).
- `services/admin-frontend/src/components/shared/EmptyState.tsx` (NEW; based on TailAdmin `Alert.tsx` visual).
- `services/admin-frontend/src/components/shared/ErrorPanel.tsx` (NEW; TanStack Query `refetch` for the Retry button).

**Apply to:** Every async surface (every page, every chart, every KPI tile). Pattern (UI-SPEC §"Empty states" + §"Error states"):
```tsx
if (isLoading) return <SkeletonChart />;             // or SkeletonRow / SkeletonKpi
if (error)     return <ErrorPanel onRetry={refetch} message="Failed to load conversations." />;
if (data.length === 0) return <EmptyState message="No conversations match these filters." />;
return /* normal render */;
```

**Copy contracts (UI-SPEC §"Empty states" verbatim):** Friendly + concrete + verb-first; per-surface copy locked in UI-SPEC.

---

### URL state via `useSearchParams` (admin FE)

**Source:** `services/admin-frontend/src/hooks/useFiltersUrl.ts` (NEW).

**Apply to:** Conversations list (filters + page); Dashboard (range + granularity via sibling `useDashboardRange.ts`); Agents list (no URL state — only 4 rows; no pagination).

**Critical rule:** Any filter change resets `page` to `1`.

**Refresh + share preserves view** (per CONTEXT.md D-23/D-30/D-23): URL is the single source of truth for filter/range state.

---

### Form validation (admin FE)

**Source:** react-hook-form v7 + zod v4 + `@hookform/resolvers` (D-36; STACK.md lock).

**Apply to:** Login form (D-33); Agent Edit form (D-19).

**Pattern:**
```tsx
const schema = z.object({ /* fields */ });
type FormData = z.infer<typeof schema>;
const form = useForm<FormData>({ resolver: zodResolver(schema) });
// Server errors via form.setError("fieldName", { type: "server", message: "..." })
```

**Server-error mapping for Agent Edit (Phase 6 D-42 — verified shape):** `detail = [{loc: ["body", "model"], msg, type}]` → `form.setError("model", { type: "server", message: detail.msg })`.

---

### Brand mark (both FEs, visually independent)

**Source — two parallel files (D-08 — NO shared file):**
- `services/user-frontend/src/components/BrandMark.tsx` (NEW; user FE).
- (Reuse same logical component in admin FE sidebar header; admin FE inlines into `AppSidebar.tsx`.)

**Wordmark string MUST be byte-identical:** `AgentKit` (UI-SPEC §"Cross-FE consistency check"). Icon MUST be `lucide:Bot`. The two FEs render the wordmark with different fonts (Inter / Outfit) — that's intentional per D-08.

**Forking story (FORK_CHECKLIST §1-3):** Commercial forks swap wordmark + icon via simple find-replace in 2 files (user FE BrandMark.tsx + admin FE AppSidebar.tsx).

---

### Dark mode (admin FE only)

**Source:** `services/admin-frontend/src/context/ThemeContext.tsx` (verbatim TailAdmin).

**Apply to:** Topbar toggle button; persists to `localStorage.theme`; toggles `<html class="dark">`.

**User FE follows the ChatKit sample's own dark-mode handling (D-06)** — separate `useColorScheme.ts` hook, sample-driven. NOT coordinated with admin FE.

---

### Mobile responsive (both FEs)

**Source — convention, not a single file:**
- Tailwind mobile-first utilities: `flex flex-col md:flex-row` (NOT `md:flex-row` after presumed-row default; Pitfall #23).
- Touch targets ≥ 44×44 via `min-w-11 min-h-11` (UI-SPEC §"Spacing Scale" exceptions; UI-SPEC §"Responsive contract").
- Hover-only interactions wrapped in `[@media(hover:hover)]:hover:bg-gray-50` arbitrary variants.
- Tables → cards below `md`: TanStack Table flips to a card list via `useMediaQuery("(min-width: 768px)")` in Conversations List + Agents List.

**Apply to:** Every page. Per-plan acceptance criteria: "test at sm/md/lg" verification step (D-41).

---

### Test wrapper utilities (admin FE)

**Source:**
- `services/admin-frontend/src/test/setup.ts` (NEW; jest-dom + cleanup).
- `services/admin-frontend/src/test/renderWithQueryClient.tsx` (NEW; wraps RTL `render` with `<QueryClientProvider>`; `client` is a fresh QueryClient per test to avoid leaks).
- `services/admin-frontend/src/test/mockWebSocket.ts` (NEW; class with `dispatchEvent` + capture of `new WebSocket` calls; used by `useConversationStream.test.ts`).

**Apply to:** Every test file in admin FE. Both FEs use the same Vitest 4.1.5 + RTL 16.3.2 + jest-dom 6.9.1 + jsdom 29.1.1 stack.

---

### Backend wire shape mirroring (TypeScript types)

**Source:** Hand-written TypeScript types under `services/admin-frontend/src/types/api.ts` (NEW); mirror Pydantic shapes at `services/backend/app/api/admin/schemas.py`.

**Apply to:** Every REST/WS call. **No runtime validation in v1** (we trust the backend; v2 may add zod schemas). Tests rely on hand-written types matching the Pydantic source.

**Critical paths (verified by reading `schemas.py`):**
- `ConversationListResponse {items, page, page_size, total, has_next}` (lines 171-182).
- `ConversationDetailResponse {conversation, turns, chatkit_items}` (lines 138-147).
- `AgentConfigResponse {key, display_name, role, model, instructions, updated_at, updated_by_admin_id}` (lines 187-201).
- `AgentConfigUpdateRequest {model?, instructions?}` (lines 204-209).
- `StatsOverviewResponse {range, kpis, volume, latency, tool_usage, durations, comparison_period}` (+ `kpi_sparklines` after Phase 7 backend amendment).
- WS frame envelope `{seq, server_ts, type, data}` (Phase 6 D-36).

---

## No Analog Found

Files that are wholly green-field — neither upstream sample nor in-repo sibling provides a direct pattern. The planner should rely on RESEARCH.md sections referenced.

| File | Role | Data Flow | Reason | Reference |
|------|------|-----------|--------|-----------|
| `user-frontend/src/components/PreChatNameScreen.tsx` | Component | writes-only | Customer-support sample has no pre-chat name screen — UFE-NEW per D-20/D-21 | RESEARCH §1 lines 540-594 |
| `user-frontend/src/hooks/useChatSession.ts` | Hook | writes-only | Sample auto-creates session on panel mount; we gate by name screen | RESEARCH §1 lines 510-535 |
| `user-frontend/src/components/BrandMark.tsx` | Component | n/a | D-07 brand mark is project-specific (lucide:Bot + "AgentKit") | UI-SPEC §"Brand mark copy" |
| `user-frontend/src/components/ChatKitErrorFallback.tsx` | Component | n/a | UI-SPEC custom; sample has no fallback markup | UI-SPEC §"Error states" |
| `admin-frontend/src/components/auth/ProtectedRoute.tsx` | Component | read-only | TailAdmin has no auth guard — login is a UI demo only upstream | RESEARCH §9 lines 1657-1675 |
| `admin-frontend/src/lib/apiClient.ts` | Util | bidirectional | TailAdmin has no auth fetch wrapper | RESEARCH §9 lines 1635-1651 |
| `admin-frontend/src/lib/jwt.ts` | Util | read-only | TailAdmin has no JWT decode | RESEARCH §9 lines 1681-1687 |
| `admin-frontend/src/hooks/useConversationStream.ts` | Hook | bidirectional (WS + cache) | No upstream WS hook; Pitfall #15 mitigation is project-specific | RESEARCH §3 lines 815-973 |
| `admin-frontend/src/hooks/useFiltersUrl.ts` | Hook | bidirectional (URL) | TailAdmin has no URL-state filter pattern (its tables are static) | RESEARCH §6 lines 1336-1385 |
| `admin-frontend/src/hooks/useDashboardRange.ts` | Hook | bidirectional (URL) | Same as above for dashboard range/granularity | RESEARCH §5; sibling `useFiltersUrl.ts` |
| `admin-frontend/src/components/conversations/JumpToLatestPill.tsx` | Component | n/a | Custom — D-15 floating bottom-centre pill | RESEARCH §4 lines 1064-1083 |
| `admin-frontend/src/components/agents/PromptEditor.tsx` | Component | bidirectional | TailAdmin has no code-editor component; CodeMirror 6 is new dep | RESEARCH §10 lines 1859-1886 |
| `admin-frontend/src/components/dashboard/KpiTile.tsx` | Component | read-only | TailAdmin's stat tiles use ApexCharts and don't apply D-25 colour semantics | RESEARCH §5; UI-SPEC §"Color" semantic palette |
| Phase 7 backend amendment for `kpi_sparklines` | Backend additive | n/a | Phase 6 didn't ship sparklines — additive in this phase per RESEARCH §5 D-24 reconciliation option (a) | RESEARCH §5 lines 1247-1268 |

For these, the planner should reference the **RESEARCH.md section + line range** as the spec source. The patterns are all sketched there with concrete code and tests.

---

## Pattern Reuse Cheatsheet (for the planner)

When authoring tasks, use this lookup to know "where do I look?":

| If the task needs to … | Reference file (or section) |
|------------------------|-----------------------------|
| Make an authenticated REST call (admin) | `lib/apiClient.ts` — apiFetch wrapper |
| Read JWT exp claim | `lib/jwt.ts` — decodeJwt |
| Open a WebSocket to backend (admin) | `hooks/useConversationStream.ts` — `Bearer.<jwt>` subprotocol; useRef + cleanup |
| Add filter state to URL | `hooks/useFiltersUrl.ts` — useSearchParams; resets page to 1 |
| Render a paginated table | TanStack Table v8 + sibling `pages/Conversations/List.tsx` |
| Render a chart | RESEARCH §5 lines 1273-1290 + fixed-height wrapper for Pitfall H |
| Show loading/empty/error per panel | `components/shared/{Skeleton,EmptyState,ErrorPanel}.tsx` triplet |
| Validate a form | react-hook-form v7 + zod v4 + zodResolver |
| Map server 422 to field error | RESEARCH §10 lines 1804-1810 — `form.setError(fieldName, {type:"server", message})` |
| Block navigation when form is dirty | `useBlocker` from react-router 7 (A2 verify shape) |
| Mount a CodeMirror editor | `components/agents/PromptEditor.tsx` — @uiw/react-codemirror + lang-markdown |
| Mount the ChatKit panel | `components/ChatKitPanel.tsx` — useChatKit self-hosted + verbatim sample |
| Show a brand wordmark | `components/BrandMark.tsx` (user FE) / inline in `AppSidebar.tsx` (admin FE) — `lucide:Bot` + `"AgentKit"` |
| Toggle dark mode (admin) | `context/ThemeContext.tsx` (verbatim TailAdmin) + topbar toggle |
| Show a destructive confirm dialog | `components/shared/ConfirmDialog.tsx` + `useBlocker` |
| Show a success toast | `components/shared/Toast.tsx` (TailAdmin Alert visual base) |
| Test a component using TanStack Query | `test/renderWithQueryClient.tsx` test wrapper |
| Test the WS hook | `test/mockWebSocket.ts` mock + assertion on `new WebSocket` constructor args |
| Render relative-time with absolute-on-hover | `date-fns` + Tailwind `[@media(hover:hover)]:` arbitrary variant |

---

## Metadata

**Analog search scope:**
- Upstream `openai/openai-chatkit-advanced-samples/examples/customer-support/frontend/src/` (researcher-fetched 2026-05-05; SHA pinned at fork plan-write per A3).
- Upstream `TailAdmin/free-react-tailwind-admin-dashboard/src/` (researcher-fetched 2026-05-05; SHA pinned at fork plan-write per A5).
- In-repo `services/backend/app/api/admin/` (Pydantic schemas as wire-shape source of truth).
- In-repo `services/backend/app/agents/` (agent_name strings: `TriageAgent`, `OrderLookupAgent`, `CatalogAgent`, `ReturnsAgent`).
- In-repo Phase 1 stubs at `services/{user,admin}-frontend/src/` (overwrite targets).

**Files scanned:** 14 stub files in repo + ~20 upstream files per fork (40 total upstream files documented in RESEARCH.md §§1, 2).

**Pattern extraction date:** 2026-05-05.

**Cross-FE consistency pegs (UI-SPEC §"Cross-FE consistency check"):**
1. Wordmark string `AgentKit` byte-identical.
2. Brand icon `lucide:Bot` identical.
3. Spacing scale (Tailwind defaults; multiples of 4) identical.
4. Typography ratios (1.5 body / 1.2 heading) identical (DIFFERENT fonts and sizes).
5. Copywriting voice (sentence case, verb-first, no exclamation marks except pre-chat greeting) identical.
6. Two different blue accents (intentional per D-05/D-08): user FE sky-500 `#0EA5E9`; admin FE brand-500 `#465FFF`.
