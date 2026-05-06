// services/admin-frontend/src/components/conversations/__tests__/MessageBubble.test.tsx
//
// Phase 7.2 item 16 (CONTEXT D-locked): MessageBubble passes
// agent_chain through to AgentNamePill so the multi-step authoring
// pill chain renders for assistant turns produced after a pure handoff.
//
// Defense-in-depth: even if a caller mistakenly passes empty content
// (the empty-content skip is Detail.tsx buildMessages' responsibility,
// NOT MessageBubble's), MessageBubble must render without crashing.

import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import MessageBubble from "../MessageBubble";
import type { Message } from "../MessageBubble";

const mkAssistant = (overrides: Partial<Message> = {}): Message => ({
  id: "m-1",
  role: "assistant",
  content: "Hello!",
  agent_name: "TriageAgent",
  timestamp: "2026-05-05T10:00:00Z",
  ...overrides,
});

describe("MessageBubble — item 16 (agent_chain rendering)", () => {
  it("renders simple agent pill when agent_chain is undefined", () => {
    render(<MessageBubble message={mkAssistant()} />);
    expect(screen.getByText("TriageAgent")).toBeInTheDocument();
    expect(screen.queryByText(/→/)).toBeNull();
  });

  it("renders multi-step chain pill when agent_chain has 2+ entries", () => {
    render(
      <MessageBubble
        message={mkAssistant({
          agent_name: "CatalogAgent",
          agent_chain: ["TriageAgent", "CatalogAgent"],
        })}
      />,
    );
    expect(
      screen.getByText("TriageAgent → CatalogAgent"),
    ).toBeInTheDocument();
  });

  it("does NOT crash when content is empty (defense-in-depth — skip is Detail.tsx's responsibility)", () => {
    const { container } = render(
      <MessageBubble message={mkAssistant({ content: "" })} />,
    );
    // The component should render WITHOUT throwing; no specific assertion
    // beyond "container has a node" because the empty-content path is
    // owned by buildMessages (item 16 chain inference).
    expect(container).toBeDefined();
  });
});
