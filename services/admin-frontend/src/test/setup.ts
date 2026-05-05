import "@testing-library/jest-dom/vitest";
import { afterEach, vi } from "vitest";
import { cleanup } from "@testing-library/react";

// ---------------------------------------------------------------
// jsdom shims — neither matchMedia nor IntersectionObserver is
// shipped by jsdom. Tests that exercise responsive logic
// (useMediaQuery in ConversationsList) and scroll-based UX
// (IntersectionObserver in ChatHistoryCard) need both. Default
// matchMedia.matches=true so most tests get the desktop view;
// individual tests can override via Object.defineProperty.
// ---------------------------------------------------------------
if (typeof window !== "undefined") {
  if (!window.matchMedia) {
    Object.defineProperty(window, "matchMedia", {
      writable: true,
      configurable: true,
      value: vi.fn().mockImplementation((query: string) => ({
        matches: true, // default to desktop in tests
        media: query,
        onchange: null,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        addListener: vi.fn(), // legacy
        removeListener: vi.fn(), // legacy
        dispatchEvent: vi.fn(),
      })),
    });
  }
  if (!window.IntersectionObserver) {
    class MockIntersectionObserver {
      root = null;
      rootMargin = "";
      thresholds: number[] = [];
      observe(): void {}
      unobserve(): void {}
      disconnect(): void {}
      takeRecords(): IntersectionObserverEntry[] {
        return [];
      }
    }
    Object.defineProperty(window, "IntersectionObserver", {
      writable: true,
      configurable: true,
      value: MockIntersectionObserver,
    });
    Object.defineProperty(globalThis, "IntersectionObserver", {
      writable: true,
      configurable: true,
      value: MockIntersectionObserver,
    });
  }
}

afterEach(() => {
  cleanup();
  // Clean up dark-mode side effects between tests so ThemeContext.test
  // and KpiTile dark-class test don't leak into each other.
  document.documentElement.classList.remove("dark");
});
