// services/admin-frontend/src/components/conversations/AgentNamePill.tsx
//
// D-14: small pill rendered ABOVE each AI message bubble in the admin
// Conversation Detail chat-history card. Uses the project-controlled
// agent_name strings from Phase 5 (TriageAgent | OrderLookupAgent |
// CatalogAgent | ReturnsAgent).
//
// XSS note (T-07-11-02 mitigation): agent_name is project-controlled
// (Phase 5 D-22 seeds the 4 strings); React renders as text content so
// no markup can be smuggled.
//
// No divider line between turns where handoffs occur (D-14) — the pill
// change alone communicates the handoff.
//
// Phase 7.2 item 16 (CONTEXT.md `<decisions>` LOCKED):
// when `chain` is provided AND has more than one entry, render the
// multi-step authoring chain (e.g. "TriageAgent → CatalogAgent") using
// the Unicode arrow `→` (NOT ASCII `->`). Single-agent turns keep the
// simple single-name pill. Chain inference happens in
// pages/Conversations/Detail.tsx buildMessages (FE-only per CONTEXT
// Claude's Discretion default; backend Turn / TurnDetail unchanged).

type Props = { agentName: string; chain?: string[] };

export default function AgentNamePill({ agentName, chain }: Props) {
  const display = chain && chain.length > 1 ? chain.join(" → ") : agentName;
  return (
    <span className="inline-flex items-center rounded-full bg-brand-50 dark:bg-brand-500/10 text-brand-500 px-2 py-0.5 text-xs font-normal mb-1">
      {display}
    </span>
  );
}
