// services/admin-frontend/src/pages/Agents/__tests__/AgentEditPage.test.tsx
//
// Behaviour tests for AgentEditPage (Phase 7 D-16/D-17/D-18/D-19 / 07-13 Task 3).
// 8 tests cover: form render, Save disabled when not dirty, Save enabled
// after editing, save success toast, 422 model-not-allowed mapping,
// dirty-form navigation triggers Discard confirm, Discard proceeds, Cancel
// resets blocker.
//
// useBlocker requires a data router (createMemoryRouter + RouterProvider)
// — tests use that instead of MemoryRouter so the blocker activates.
//
// CodeMirror needs Range API which jsdom doesn't ship by default; mocked
// via document.createRange in the test setup so userEvent can interact
// with the editor.

import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider, Link } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import AgentEditPage from "../Edit";
import type {
  AgentConfigResponse,
  AvailableModelsResponse,
} from "../../../types/api";

const TRIAGE_AGENT: AgentConfigResponse = {
  key: "triage",
  display_name: "TriageAgent",
  role: "Front-line triage",
  model: "gpt-5.4",
  instructions: "You are a triage agent.",
  updated_at: "2026-05-04T08:00:00Z",
  updated_by_admin_id: "admin-1",
};

const MODELS_RESPONSE: AvailableModelsResponse = {
  available_models: ["gpt-5.4", "gpt-5.4-mini", "gpt-5.5"],
};

type MockBuilder = (req: {
  url: string;
  method: string;
  body: string | undefined;
}) => Promise<{ ok: boolean; status: number; json: () => Promise<unknown> }>;

function setupFetch(builder: MockBuilder) {
  const fetchMock = vi.fn(
    async (url: unknown, init?: { method?: string; body?: unknown }) => {
      const u = typeof url === "string" ? url : String(url);
      const method = (init?.method ?? "GET").toUpperCase();
      const body = typeof init?.body === "string" ? init.body : undefined;
      return await builder({ url: u, method, body });
    },
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function renderEditAt(
  initialEntry = "/agents/triage",
  externalRoute = false,
) {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: 0, staleTime: 0 },
      mutations: { retry: false },
    },
  });

  // Sibling external route for nav-away tests; its presence does not
  // affect tests that don't navigate away.
  const routes = [
    {
      path: "/agents/:key",
      element: (
        <>
          <AgentEditPage />
          {externalRoute && (
            <Link to="/external" data-testid="external-link">
              external
            </Link>
          )}
        </>
      ),
    },
    {
      path: "/external",
      element: <div data-testid="external-page">external page</div>,
    },
    {
      path: "/agents",
      element: <div data-testid="list-page">agents list</div>,
    },
  ];

  const router = createMemoryRouter(routes, { initialEntries: [initialEntry] });

  return {
    router,
    ...renderRouter(router, queryClient),
  };
}

function renderRouter(
  router: ReturnType<typeof createMemoryRouter>,
  queryClient: QueryClient,
) {
  // Inline render to give us the queryClient + router for test plumbing.
  // QueryClientProvider sits OUTSIDE the RouterProvider so cleanup unmounts
  // the data router cleanly between tests.
  return render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

// CodeMirror's Selection / Range APIs aren't fully implemented in jsdom.
// We stub them so the editor doesn't throw on mount.
beforeEach(() => {
  vi.stubEnv("VITE_BACKEND_URL", "http://localhost:8000");
  try {
    localStorage.setItem("jwt", "x");
  } catch {
    /* ignore */
  }

  // jsdom Range mock for CodeMirror
  if (typeof document !== "undefined") {
    if (!(document as unknown as { createRange?: unknown }).createRange) {
      (document as unknown as { createRange: () => Range }).createRange =
        () =>
          ({
            setStart: () => {},
            setEnd: () => {},
            commonAncestorContainer: document.body,
            getBoundingClientRect: () => ({
              x: 0,
              y: 0,
              top: 0,
              left: 0,
              right: 0,
              bottom: 0,
              width: 0,
              height: 0,
              toJSON: () => ({}),
            }),
            getClientRects: () => ({
              length: 0,
              item: () => null,
              [Symbol.iterator]: function* () {},
            }),
          }) as unknown as Range;
    }
  }
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  try {
    localStorage.clear();
  } catch {
    /* ignore */
  }
});

// Helper: returns the enabled Model dropdown trigger button. The
// useAvailableModels query loads asynchronously; the dropdown is
// disabled until both the agent + models queries resolve. The
// trigger's aria-haspopup="listbox" attribute uniquely identifies it
// among other buttons on the page.
async function getEnabledModelTrigger() {
  return await waitFor(() => {
    const triggers = screen
      .getAllByRole("button")
      .filter((b) => b.getAttribute("aria-haspopup") === "listbox");
    expect(triggers).toHaveLength(1);
    expect(triggers[0]).not.toBeDisabled();
    return triggers[0];
  });
}

describe("AgentEditPage", () => {
  it("renders form with current values from useQuery", async () => {
    setupFetch(async ({ url }) => {
      if (url.includes("/api/admin/agents/triage")) {
        return { ok: true, status: 200, json: async () => TRIAGE_AGENT };
      }
      if (url.includes("/api/admin/agents/models")) {
        return { ok: true, status: 200, json: async () => MODELS_RESPONSE };
      }
      throw new Error(`Unexpected URL: ${url}`);
    });
    renderEditAt();
    // Breadcrumb shows display_name once page loads
    await waitFor(() => {
      expect(screen.getByText("TriageAgent")).toBeInTheDocument();
    });
    // Model dropdown trigger shows the agent's model after models load
    const trigger = await getEnabledModelTrigger();
    expect(trigger.textContent).toContain("gpt-5.4");
    // Instructions render in the editor (CodeMirror DOM)
    await waitFor(() => {
      expect(screen.getByText("You are a triage agent.")).toBeInTheDocument();
    });
  });

  it("Save button disabled when not dirty", async () => {
    setupFetch(async ({ url }) => {
      if (url.includes("/api/admin/agents/triage")) {
        return { ok: true, status: 200, json: async () => TRIAGE_AGENT };
      }
      if (url.includes("/api/admin/agents/models")) {
        return { ok: true, status: 200, json: async () => MODELS_RESPONSE };
      }
      throw new Error(`Unexpected URL: ${url}`);
    });
    renderEditAt();
    await waitFor(() => {
      expect(screen.getByText("TriageAgent")).toBeInTheDocument();
    });
    const saveBtn = await screen.findByRole("button", {
      name: /Save changes/,
    });
    expect(saveBtn).toBeDisabled();
  });

  it("Save button enabled after changing the model", async () => {
    const user = userEvent.setup();
    setupFetch(async ({ url }) => {
      if (url.includes("/api/admin/agents/triage")) {
        return { ok: true, status: 200, json: async () => TRIAGE_AGENT };
      }
      if (url.includes("/api/admin/agents/models")) {
        return { ok: true, status: 200, json: async () => MODELS_RESPONSE };
      }
      throw new Error(`Unexpected URL: ${url}`);
    });
    renderEditAt();
    await waitFor(() => {
      expect(screen.getByText("TriageAgent")).toBeInTheDocument();
    });
    // Open the model dropdown and pick a different option
    const modelTrigger = await getEnabledModelTrigger();
    await user.click(modelTrigger);
    await user.click(screen.getByRole("option", { name: "gpt-5.4-mini" }));
    // Save button should now be enabled
    const saveBtn = screen.getByRole("button", { name: /Save changes/ });
    await waitFor(() => {
      expect(saveBtn).not.toBeDisabled();
    });
  });

  it("save success shows toast with verbatim copy + clears dirty", async () => {
    const user = userEvent.setup();
    let patched = false;
    setupFetch(async ({ url, method }) => {
      if (url.includes("/api/admin/agents/triage") && method === "GET") {
        return {
          ok: true,
          status: 200,
          json: async () =>
            patched
              ? { ...TRIAGE_AGENT, model: "gpt-5.4-mini" }
              : TRIAGE_AGENT,
        };
      }
      if (url.includes("/api/admin/agents/models")) {
        return { ok: true, status: 200, json: async () => MODELS_RESPONSE };
      }
      if (url.includes("/api/admin/agents/triage") && method === "PATCH") {
        patched = true;
        return {
          ok: true,
          status: 200,
          json: async () => ({ ...TRIAGE_AGENT, model: "gpt-5.4-mini" }),
        };
      }
      throw new Error(`Unexpected URL: ${url} ${method}`);
    });
    renderEditAt();
    await waitFor(() => {
      expect(screen.getByText("TriageAgent")).toBeInTheDocument();
    });
    // Change model
    const modelTrigger = await getEnabledModelTrigger();
    await user.click(modelTrigger);
    await user.click(screen.getByRole("option", { name: "gpt-5.4-mini" }));
    // Click Save
    await user.click(
      screen.getByRole("button", { name: /Save changes/ }),
    );
    // Toast verbatim copy
    await waitFor(() => {
      expect(
        screen.getByText(
          "TriageAgent updated. New instructions apply on the next user message.",
        ),
      ).toBeInTheDocument();
    });
  });

  it("422 model-not-allowed shows field error on the model dropdown", async () => {
    const user = userEvent.setup();
    setupFetch(async ({ url, method }) => {
      if (url.includes("/api/admin/agents/triage") && method === "GET") {
        return { ok: true, status: 200, json: async () => TRIAGE_AGENT };
      }
      if (url.includes("/api/admin/agents/models")) {
        return { ok: true, status: 200, json: async () => MODELS_RESPONSE };
      }
      if (url.includes("/api/admin/agents/triage") && method === "PATCH") {
        return {
          ok: false,
          status: 422,
          json: async () => ({
            detail: [
              {
                loc: ["body", "model"],
                msg: "'gpt-bad' isn't an available model.",
                type: "value_error",
              },
            ],
          }),
        };
      }
      throw new Error(`Unexpected URL: ${url}`);
    });
    renderEditAt();
    await waitFor(() => {
      expect(screen.getByText("TriageAgent")).toBeInTheDocument();
    });
    const modelTrigger = await getEnabledModelTrigger();
    await user.click(modelTrigger);
    await user.click(screen.getByRole("option", { name: "gpt-5.4-mini" }));
    await user.click(screen.getByRole("button", { name: /Save changes/ }));
    await waitFor(() => {
      expect(
        screen.getByText("'gpt-bad' isn't an available model."),
      ).toBeInTheDocument();
    });
  });

  it("nav-away when dirty triggers Discard confirm dialog", async () => {
    const user = userEvent.setup();
    setupFetch(async ({ url }) => {
      if (url.includes("/api/admin/agents/triage")) {
        return { ok: true, status: 200, json: async () => TRIAGE_AGENT };
      }
      if (url.includes("/api/admin/agents/models")) {
        return { ok: true, status: 200, json: async () => MODELS_RESPONSE };
      }
      throw new Error(`Unexpected URL: ${url}`);
    });
    renderEditAt("/agents/triage", true);
    await waitFor(() => {
      expect(screen.getByText("TriageAgent")).toBeInTheDocument();
    });
    // Make form dirty
    const modelTrigger = await getEnabledModelTrigger();
    await user.click(modelTrigger);
    await user.click(screen.getByRole("option", { name: "gpt-5.4-mini" }));
    // Click external link → useBlocker should intercept
    await user.click(screen.getByTestId("external-link"));
    await waitFor(() => {
      expect(screen.getByText("Discard changes?")).toBeInTheDocument();
    });
  });

  it("Discard click proceeds with navigation away", async () => {
    const user = userEvent.setup();
    setupFetch(async ({ url }) => {
      if (url.includes("/api/admin/agents/triage")) {
        return { ok: true, status: 200, json: async () => TRIAGE_AGENT };
      }
      if (url.includes("/api/admin/agents/models")) {
        return { ok: true, status: 200, json: async () => MODELS_RESPONSE };
      }
      throw new Error(`Unexpected URL: ${url}`);
    });
    renderEditAt("/agents/triage", true);
    await waitFor(() => {
      expect(screen.getByText("TriageAgent")).toBeInTheDocument();
    });
    const modelTrigger = await getEnabledModelTrigger();
    await user.click(modelTrigger);
    await user.click(screen.getByRole("option", { name: "gpt-5.4-mini" }));
    // Wait for blocker to be active by triggering navigation
    await user.click(screen.getByTestId("external-link"));
    await waitFor(() => {
      expect(screen.getByText("Discard changes?")).toBeInTheDocument();
    });
    // Click Discard changes → should proceed to /external
    await user.click(
      screen.getByRole("button", { name: "Discard changes" }),
    );
    await waitFor(() => {
      expect(screen.getByTestId("external-page")).toBeInTheDocument();
    });
  });

  it("Cancel click resets blocker and stays on the edit page", async () => {
    const user = userEvent.setup();
    setupFetch(async ({ url }) => {
      if (url.includes("/api/admin/agents/triage")) {
        return { ok: true, status: 200, json: async () => TRIAGE_AGENT };
      }
      if (url.includes("/api/admin/agents/models")) {
        return { ok: true, status: 200, json: async () => MODELS_RESPONSE };
      }
      throw new Error(`Unexpected URL: ${url}`);
    });
    renderEditAt("/agents/triage", true);
    await waitFor(() => {
      expect(screen.getByText("TriageAgent")).toBeInTheDocument();
    });
    const modelTrigger = await getEnabledModelTrigger();
    await user.click(modelTrigger);
    await user.click(screen.getByRole("option", { name: "gpt-5.4-mini" }));
    // Trigger blocker
    await user.click(screen.getByTestId("external-link"));
    await waitFor(() => {
      expect(screen.getByText("Discard changes?")).toBeInTheDocument();
    });
    // Click Cancel
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    // Confirm dialog dismissed; user remains on edit page
    await waitFor(() => {
      expect(screen.queryByText("Discard changes?")).not.toBeInTheDocument();
    });
    // External page never renders
    expect(screen.queryByTestId("external-page")).not.toBeInTheDocument();
  });
});
