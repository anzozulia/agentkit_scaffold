// services/admin-frontend/src/components/conversations/__tests__/AgentNamePill.test.tsx
//
// Phase 7.2 item 16 (CONTEXT D-locked): multi-step authoring pill chain
// rendering for AgentNamePill. Verifies:
// - simple pill (no chain or chain.length <= 1) → renders agentName only
// - chain.length > 1 → renders chain.join(" → ") with Unicode arrow →
//   (NOT ASCII -> per CONTEXT.md `<decisions>`)
// - 3-step chain renders all three names with arrows between
//
// Pure prop-construction tests; the chain INFERENCE logic (which decides
// whether agent_chain is populated) lives in pages/Conversations/Detail.tsx
// buildMessages and is not tested here (handled by component tests at the
// page level if/when added).

import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import AgentNamePill from "../AgentNamePill";

describe("AgentNamePill — item 16 (chain rendering)", () => {
  it("renders just agentName when no chain prop is provided", () => {
    render(<AgentNamePill agentName="TriageAgent" />);
    expect(screen.getByText("TriageAgent")).toBeInTheDocument();
  });

  it("renders just agentName when chain has one entry (single-agent turn)", () => {
    render(<AgentNamePill agentName="TriageAgent" chain={["TriageAgent"]} />);
    expect(screen.getByText("TriageAgent")).toBeInTheDocument();
    // Confirm no Unicode arrow appears in this single-agent case.
    expect(screen.queryByText(/→/)).toBeNull();
  });

  it("renders chain.join(' → ') with Unicode arrow (NOT '->') when chain has > 1 entry", () => {
    render(
      <AgentNamePill
        agentName="CatalogAgent"
        chain={["TriageAgent", "CatalogAgent"]}
      />,
    );
    expect(
      screen.getByText("TriageAgent → CatalogAgent"),
    ).toBeInTheDocument();
    // Negative assertion: the literal ASCII "->" should not appear.
    expect(screen.queryByText(/->/)).toBeNull();
  });

  it("renders 3-step chain like 'A → B → C'", () => {
    render(<AgentNamePill agentName="C" chain={["A", "B", "C"]} />);
    expect(screen.getByText("A → B → C")).toBeInTheDocument();
  });
});
