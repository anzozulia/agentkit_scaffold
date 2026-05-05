import "@testing-library/jest-dom/vitest";
import { afterEach, vi } from "vitest";
import { cleanup } from "@testing-library/react";

// lib/config.ts hard-fails at module load on missing VITE_* env (T-07-01-01).
// Stub Vite-style env vars BEFORE any test imports a module that touches
// lib/config.ts (transitively or directly). Real values come from .env at
// dev/build time; tests just need non-empty strings to satisfy the guard.
vi.stubEnv("VITE_BACKEND_URL", "http://test-backend:8000");
vi.stubEnv("VITE_CHATKIT_DOMAIN_KEY", "test-domain-key");

afterEach(() => {
  cleanup();
});
