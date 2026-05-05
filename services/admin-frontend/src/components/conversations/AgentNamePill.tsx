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

type Props = { agentName: string };

export default function AgentNamePill({ agentName }: Props) {
  return (
    <span className="inline-flex items-center rounded-full bg-brand-50 dark:bg-brand-500/10 text-brand-500 px-2 py-0.5 text-xs font-normal mb-1">
      {agentName}
    </span>
  );
}
