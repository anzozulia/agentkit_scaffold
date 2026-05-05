import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import BrandMark from "../BrandMark";

describe("BrandMark", () => {
  it("renders the AgentKit wordmark", () => {
    render(<BrandMark />);
    expect(screen.getByText("AgentKit")).toBeInTheDocument();
  });

  it("scales the icon when size=lg", () => {
    const { container } = render(<BrandMark size="lg" />);
    // lucide renders an svg; size="lg" maps to w-8 h-8 per the contract.
    const svg = container.querySelector("svg");
    expect(svg?.classList.contains("w-8")).toBe(true);
  });
});
