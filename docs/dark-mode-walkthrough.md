# Phase 7.2 — Item 6 Dark Mode Walkthrough

This checklist is the manual-sweep gate for ROADMAP item 6: "Dark mode is rebuilt to actually work everywhere." Per CONTEXT.md `<phase_specific_constraints>` Manual-sweep gate (NEW) and RESEARCH §"Item 6 — Dark mode rebuild" — Vitest cannot detect "background goes dark but card edges remain light" or "Recharts axis text fill" issues; only a real-browser sweep can. **This file IS the acceptance proof for item 6.**

Plan `07.2-13` landed the dark-mode CSS rebuild in `services/admin-frontend/src/index.css` (Phase 7.2 polish sub-block: Recharts axis/grid/tooltip, react-day-picker dark-mode structural surfaces, CodeMirror PromptEditor, bespoke `<select>` elements). The checklist below is the structured manifest for the recorded sweep that follows.

## How to Run the Sweep

1. Start the stack: `docker compose up -d admin-frontend backend postgres redis`.
2. Navigate to `http://localhost:5174` and sign in to the admin panel.
3. Open this file in an editor (or read-mode view alongside the browser).
4. For each page section below:
   1. Navigate to the listed page.
   2. Toggle dark mode via the AppHeader sun/moon button.
   3. Visually verify each row's surface honors dark mode (background dark, borders visible, text legible, no light-text-on-light-bg, no light-bg-on-dark-page).
   4. If the surface passes: change `- [ ]` to `- [x]` and (optionally) add a screenshot path under the row's `Screenshot:` slot.
   5. If the surface fails: write the failure description in the row's `Notes:` line, raise the fix (Tailwind `dark:` utility on the component for component-level issues; `services/admin-frontend/src/index.css` Phase 7.2 polish sub-block for third-party CSS issues), retest, then tick.
5. After every row is ticked, fill the **Reviewer Sign-off** table at the bottom (Reviewer / Date / Notes / Commit refs).
6. Commit this file. The committed-and-fully-ticked checklist IS the acceptance proof for item 6.

## Sign-off Gate

- Phase 7.2 cannot ship until every row below is ticked.
- A failing row blocks the phase. The reviewer files a regression note in the row's `Notes:` line and raises a follow-up plan.
- Vitest pass alone is insufficient (per CONTEXT `<phase_specific_constraints>`).

## Per-Page Checklist

### Login (`/login`)

- [ ] Dark toggle switches background to gray-900
  - Notes: _________
  - Screenshot: _________
- [ ] Form inputs (email, password) have dark-variant styles (border + bg + placeholder text)
  - Notes: _________
  - Screenshot: _________
- [ ] Submit button visible in both modes (no light-bg-on-dark-page)
  - Notes: _________
  - Screenshot: _________

### Dashboard (`/dashboard`)

- [ ] KPI tile backgrounds (gray-dark) render correctly
  - Notes: _________
  - Screenshot: _________
- [ ] KPI tile borders visible (no invisible card edges)
  - Notes: _________
  - Screenshot: _________
- [ ] KPI tile text legible (no dark-text-on-dark-bg)
  - Notes: _________
  - Screenshot: _________
- [ ] Volume Chart axis text + gridlines visible (Phase 7.2 Recharts polish covers this — verify .recharts-text fill is gray-400)
  - Notes: _________
  - Screenshot: _________
- [ ] Latency Chart axis + lines + legend visible (Phase 7.2 Recharts polish: .dark .recharts-legend-item-text gray-400)
  - Notes: _________
  - Screenshot: _________
- [ ] Tool Usage Chart bars + axis visible (verify horizontal bars contrast against gray-dark)
  - Notes: _________
  - Screenshot: _________
- [ ] Tool Usage Chart YAxis truncation tickFormatter renders ellipsis on long tool names
  - Notes: _________
  - Screenshot: _________
- [ ] Duration Histogram bars + axis visible
  - Notes: _________
  - Screenshot: _________
- [ ] Recharts tooltip on hover shows gray-900 bg + gray-700 border + gray-200 text (Phase 7.2 polish)
  - Notes: _________
  - Screenshot: _________
- [ ] RangeGranularityDropdown popover dark-styled (native `<select>` honors color-scheme: dark)
  - Notes: _________
  - Screenshot: _________

### Conversations List (`/conversations`)

- [ ] Table header dark-styled
  - Notes: _________
  - Screenshot: _________
- [ ] Table rows alternating zebra preserved in dark mode
  - Notes: _________
  - Screenshot: _________
- [ ] Filter bar inputs dark-styled (search, status select, agent select)
  - Notes: _________
  - Screenshot: _________
- [ ] Filter chips visible in both modes
  - Notes: _________
  - Screenshot: _________
- [ ] DateRangePicker trigger label dark-styled
  - Notes: _________
  - Screenshot: _________
- [ ] DateRangePicker popover dark-styled (Phase 7.2 polish: .dark .rdp-root bg gray-dark, weekday text gray-400, range middle brand-500/16%)
  - Notes: _________
  - Screenshot: _________
- [ ] DateRangePicker selected day visible in dark mode (brand-400 accent)
  - Notes: _________
  - Screenshot: _________
- [ ] Pagination footer dark-styled (page numbers, prev/next buttons)
  - Notes: _________
  - Screenshot: _________
- [ ] Empty state dark-styled
  - Notes: _________
  - Screenshot: _________
- [ ] Error state dark-styled
  - Notes: _________
  - Screenshot: _________
- [ ] Mobile card list dark-styled (resize browser to <768px)
  - Notes: _________
  - Screenshot: _________

### Conversation Detail (`/conversations/:id`) with Turn Detail revealed

- [ ] ChatHistoryCard background dark
  - Notes: _________
  - Screenshot: _________
- [ ] MessageBubble user variant dark (brand accent)
  - Notes: _________
  - Screenshot: _________
- [ ] MessageBubble assistant variant dark (gray-dark bg, light text)
  - Notes: _________
  - Screenshot: _________
- [ ] AgentNamePill (single agent) dark
  - Notes: _________
  - Screenshot: _________
- [ ] AgentNamePill (multi-step chain — `TriageAgent → OrderLookupAgent`) dark
  - Notes: _________
  - Screenshot: _________
- [ ] ConversationInfoCard dark (header + body + meta rows)
  - Notes: _________
  - Screenshot: _________
- [ ] TurnDetailCard dark (header, status badge, duration row)
  - Notes: _________
  - Screenshot: _________
- [ ] ToolCallCard collapsed state dark
  - Notes: _________
  - Screenshot: _________
- [ ] ToolCallCard expanded state dark (JSON syntax highlight legible)
  - Notes: _________
  - Screenshot: _________
- [ ] JumpToLatestPill dark
  - Notes: _________
  - Screenshot: _________
- [ ] ErrorPanel (Turn failed badge) dark
  - Notes: _________
  - Screenshot: _________
- [ ] Right-pane swap animation (framer-motion) does not flash light-bg during transition
  - Notes: _________
  - Screenshot: _________

### Agents List (`/agents`)

- [ ] Table dark-styled (header + rows)
  - Notes: _________
  - Screenshot: _________
- [ ] Status badges dark (active vs inactive variants)
  - Notes: _________
  - Screenshot: _________
- [ ] Agent name link hover state dark
  - Notes: _________
  - Screenshot: _________

### Agents Edit (`/agents/:key`)

- [ ] Breadcrumb dark
  - Notes: _________
  - Screenshot: _________
- [ ] ModelDropdown dark popover (option list bg + hover state)
  - Notes: _________
  - Screenshot: _________
- [ ] PromptEditor (CodeMirror) dark theme applied (Phase 7.2 polish: .dark .cm-editor text gray-200, gutter gray-500, selection brand-500/32%)
  - Notes: _________
  - Screenshot: _________
- [ ] PromptEditor active line + active gutter visible in dark mode
  - Notes: _________
  - Screenshot: _________
- [ ] Save button (primary action) dark
  - Notes: _________
  - Screenshot: _________
- [ ] Toast (success / error) dark
  - Notes: _________
  - Screenshot: _________
- [ ] ConfirmDialog dark (modal bg, button row)
  - Notes: _________
  - Screenshot: _________

### AppSidebar (visible on every authenticated page)

- [ ] Sidebar background gray-dark
  - Notes: _________
  - Screenshot: _________
- [ ] Nav row hover dark
  - Notes: _________
  - Screenshot: _________
- [ ] Active row highlight visible in dark mode (border-l-2 border-blue-500 baseline transparent — item 5 fix)
  - Notes: _________
  - Screenshot: _________
- [ ] Logout button (NEW per item 4) dark-styled and visible at sidebar bottom
  - Notes: _________
  - Screenshot: _________

### AppHeader (visible on every authenticated page)

- [ ] Header background dark
  - Notes: _________
  - Screenshot: _________
- [ ] Dark-toggle button visible in both modes (icon legible)
  - Notes: _________
  - Screenshot: _________
- [ ] Admin email text legible
  - Notes: _________
  - Screenshot: _________

### 404 page (`/notfound`)

- [ ] Page banner dark-styled
  - Notes: _________
  - Screenshot: _________
- [ ] Back-to-dashboard link dark
  - Notes: _________
  - Screenshot: _________

## Reviewer Sign-off

| Field | Value |
|-------|-------|
| Reviewer | _________________ |
| Date | _________________ |
| Notes | _________________ |
| Commit refs (failures fixed during sweep) | _________________ |

Per phase guardrail: this checklist is committed AS the acceptance for item 6. A passing checklist IS the proof; no Vitest assertion replaces it.

## Phase 7.2 Polish CSS Reference

For convenience during the sweep — the rules added to `services/admin-frontend/src/index.css` by plan 07.2-13:

- **Recharts** — `.recharts-text` fill, `.recharts-cartesian-grid line` stroke, axis line stroke, tick line stroke; `.dark` variants of all four; `.dark .recharts-tooltip-wrapper .recharts-default-tooltip` bg/border/color; `.dark .recharts-legend-item-text` color.
- **react-day-picker** — `.dark .rdp-root` bg gray-dark + text gray-200; `.dark .rdp-caption_label` + `.rdp-month_caption` gray-200; `.dark .rdp-head_cell` + `.rdp-weekday` gray-400; `.dark .rdp-nav_button` + `.rdp-button_previous` + `.rdp-button_next` gray-200; `.dark .rdp-day_button:hover:not([disabled]):not(.rdp-selected)` white/6%; `.dark .rdp-day_outside .rdp-day_button` gray-600.
- **CodeMirror** — `.dark .cm-editor` transparent bg + gray-200 text; `.dark .cm-editor .cm-content` caret-color gray-200; `.dark .cm-editor .cm-cursor` border-left gray-200; `.dark .cm-editor .cm-selectionBackground` brand-500/32%; `.dark .cm-editor .cm-activeLine` white/4%; `.dark .cm-editor .cm-gutters` text gray-500 + border gray-700; `.dark .cm-editor .cm-activeLineGutter` white/4%.
- **Bespoke `<select>` elements** — `.dark select` color-scheme: dark.

If a sweep row fails because a third-party surface is not covered above, the fix is an addition to the Phase 7.2 polish sub-block. If a row fails because a component lacks a `dark:` Tailwind utility, the fix is on the component.
