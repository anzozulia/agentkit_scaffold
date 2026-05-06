# Phase 7.2 — Item 6 Dark Mode Walkthrough

This checklist is the manual-sweep gate for ROADMAP item 6: "Dark mode is rebuilt to actually work everywhere." Per CONTEXT.md `<domain>` "Manual-sweep gate (NEW)" and RESEARCH §"Item 6 — Dark mode rebuild" — Vitest cannot detect "background goes dark but card edges remain light" or "Recharts axis text fill" issues; only a real-browser sweep can. This file IS the acceptance proof for item 6.

The walkthrough is run AFTER Wave 5 plan 07.2-13 lands the dark-mode CSS rebuild. The reviewer opens each listed page in a real browser (or Chrome DevTools dark-mode emulation), toggles the theme via the AppHeader sun/moon button, and ticks each row that displays correctly. A row that fails gets a written note; the reviewer does NOT tick failing rows until the failure is fixed.

## Sign-off Gate

- Phase 7.2 cannot ship until every row below is ticked.
- A failing row blocks the phase. The reviewer files a regression note in the row's blank line + raises a follow-up plan.

## Per-Page Checklist

### Login (`/login`)
- [ ] Dark toggle switches background to gray-900
- [ ] Form inputs (email, password) have dark-variant styles
- [ ] Submit button visible in both modes

### Dashboard (`/dashboard`)
- [ ] KPI tile backgrounds (gray-dark) render correctly
- [ ] KPI tile borders visible
- [ ] KPI tile text legible (no dark-text-on-dark-bg)
- [ ] Volume Chart axis text + gridlines visible
- [ ] Latency Chart axis + lines visible
- [ ] Tool Usage Chart bars + axis visible
- [ ] Duration Histogram bars + axis visible
- [ ] RangeGranularityDropdown popover dark-styled

### Conversations List (`/conversations`)
- [ ] Table header dark-styled
- [ ] Table rows alternating zebra preserved in dark mode
- [ ] Filter bar inputs dark-styled
- [ ] Filter chips visible in both modes
- [ ] DateRangePicker popover dark-styled (NOTE: react-day-picker default style.css is light-only; this requires custom CSS)
- [ ] Pagination footer dark-styled
- [ ] Empty state dark-styled
- [ ] Error state dark-styled
- [ ] Mobile card list dark-styled

### Conversation Detail (`/conversations/:id`) with Turn Detail revealed
- [ ] ChatHistoryCard background dark
- [ ] MessageBubble user variant dark
- [ ] MessageBubble assistant variant dark
- [ ] AgentNamePill (single + chain) dark
- [ ] ConversationInfoCard dark
- [ ] TurnDetailCard dark
- [ ] ToolCallCard collapsed state dark
- [ ] ToolCallCard expanded state dark (JSON syntax highlight)
- [ ] JumpToLatestPill dark
- [ ] ErrorPanel (Turn failed badge) dark

### Agents List (`/agents`)
- [ ] Table dark-styled
- [ ] Status badges dark

### Agents Edit (`/agents/:key`)
- [ ] Breadcrumb dark
- [ ] ModelDropdown dark popover
- [ ] PromptEditor (CodeMirror) dark theme applied
- [ ] Toast (success / error) dark
- [ ] ConfirmDialog dark

### AppSidebar
- [ ] Nav row hover dark
- [ ] Active row highlight visible in dark mode (border-blue-500 baseline transparent)
- [ ] Logout button (NEW per item 4) dark-styled

### AppHeader
- [ ] Dark-toggle button visible in both modes
- [ ] Admin email text legible

### 404 page (`/notfound`)
- [ ] Page banner dark-styled

## Reviewer Sign-off

| Field | Value |
|-------|-------|
| Reviewer | _________________ |
| Date | _________________ |
| Notes | _________________ |

Per phase guardrail: this checklist is committed AS the acceptance for item 6. A passing checklist IS the proof; no Vitest assertion replaces it.
