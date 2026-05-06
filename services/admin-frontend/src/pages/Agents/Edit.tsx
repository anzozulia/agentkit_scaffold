// services/admin-frontend/src/pages/Agents/Edit.tsx
//
// Production AgentEditPage (Phase 7 D-16/D-17/D-18/D-19 / 07-13 Task 3).
// AGNT-03: useQuery loads agent by key; ModelDropdown + PromptEditor
// render the model + instructions fields.
// AGNT-04: useMutation PATCHes /api/admin/agents/{key}; toast on success;
// 422 model-not-allowed maps to a field-level error on ModelDropdown.
// AGNT-05: backend already guarantees no-restart per Phase 5 D-22; the FE
// surfaces this via the toast copy ("New instructions apply on the next
// user message.").
//
// useBlocker requires a data router context (createBrowserRouter +
// RouterProvider in App.tsx — see App.tsx for the migration). When the
// form is dirty, navigation away triggers ConfirmDialog (D-19).
//
// 422 mapping: backend Phase 6 D-42 returns
// `detail = [{loc: ["body","model"], msg, type}]`; we extract the model
// error and call form.setError("model", ...) — the error renders below
// the dropdown.

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useBlocker, useParams } from "react-router";
import { z } from "zod";
import ModelDropdown from "../../components/agents/ModelDropdown";
import PromptEditor from "../../components/agents/PromptEditor";
import ConfirmDialog from "../../components/shared/ConfirmDialog";
import ErrorPanel from "../../components/shared/ErrorPanel";
import Toast from "../../components/shared/Toast";
import { apiFetch } from "../../lib/apiClient";
import type { AgentConfigResponse } from "../../types/api";

const formSchema = z.object({
  model: z.string().min(1, "Model required"),
  instructions: z.string().min(1, "Instructions required"),
});
type FormData = z.infer<typeof formSchema>;

export default function AgentEditPage() {
  const { key } = useParams<{ key: string }>();
  const queryClient = useQueryClient();
  const [toastMessage, setToastMessage] = useState<string | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);

  const agentQuery = useQuery<AgentConfigResponse>({
    queryKey: ["agents", key],
    queryFn: async () => {
      const res = await apiFetch(`/api/admin/agents/${key}`);
      if (!res.ok) throw new Error(`Agent fetch failed: ${res.status}`);
      return res.json();
    },
    enabled: !!key,
  });

  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    defaultValues: agentQuery.data
      ? {
          model: agentQuery.data.model,
          instructions: agentQuery.data.instructions,
        }
      : { model: "", instructions: "" },
  });

  // Re-initialize the form when the agent loads (TanStack Query
  // refetch behaviour). This is the right hook for "form values
  // depend on a remote query" — react-hook-form's defaultValues
  // are read once at first render.
  useEffect(() => {
    if (agentQuery.data) {
      form.reset({
        model: agentQuery.data.model,
        instructions: agentQuery.data.instructions,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [agentQuery.data]);

  const isDirty = form.formState.isDirty;
  const blocker = useBlocker(
    ({ currentLocation, nextLocation }) =>
      isDirty && currentLocation.pathname !== nextLocation.pathname,
  );

  const mutation = useMutation({
    mutationFn: async (data: FormData) => {
      const res = await apiFetch(`/api/admin/agents/${key}`, {
        method: "PATCH",
        body: JSON.stringify(data),
      });
      if (res.status === 422) {
        const body = (await res.json()) as {
          detail: { loc: string[]; msg: string; type: string }[];
        };
        const modelErr = body.detail.find((d) => d.loc.includes("model"));
        if (modelErr) {
          form.setError("model", { type: "server", message: modelErr.msg });
        }
        throw new Error("Validation failed");
      }
      if (!res.ok) {
        throw new Error(`Save failed: ${res.status}`);
      }
      return (await res.json()) as AgentConfigResponse;
    },
    onSuccess: (updated) => {
      queryClient.setQueryData(["agents", key], updated);
      queryClient.invalidateQueries({ queryKey: ["agents"] });
      form.reset({
        model: updated.model,
        instructions: updated.instructions,
      });
      setServerError(null);
      // Toast copy verbatim (UI-SPEC §"Toast / inline-success" line 237;
      // references AGNT-05 / Phase 6 D-42 no-restart guarantee).
      setToastMessage(
        `${updated.display_name} updated. New instructions apply on the next user message.`,
      );
    },
    onError: (err) => {
      if (err instanceof Error && err.message !== "Validation failed") {
        // T-07-13-03 mitigation: generic copy; never echoes backend
        // error.message.
        setServerError("Couldn't save changes. Please try again.");
      }
    },
  });

  if (!key) return null;
  if (agentQuery.isLoading) {
    return <div className="p-6 text-sm text-gray-500 dark:text-gray-400">Loading…</div>;
  }
  if (agentQuery.error || !agentQuery.data) {
    return (
      <ErrorPanel
        message="Failed to load agent."
        onRetry={() => agentQuery.refetch()}
      />
    );
  }
  const agent = agentQuery.data;

  return (
    <div className="p-3 max-w-3xl space-y-6">
      {/* Breadcrumb (D-16) */}
      <nav
        aria-label="Breadcrumb"
        className="flex items-center gap-2 text-sm text-gray-500 dark:text-gray-400"
      >
        <Link
          to="/agents"
          className="hover:text-brand-500 inline-flex items-center gap-1"
        >
          <ArrowLeft className="w-4 h-4" /> Agents
        </Link>
        <span>›</span>
        <span className="text-gray-900 dark:text-gray-100">
          {agent.display_name}
        </span>
      </nav>

      <form
        onSubmit={form.handleSubmit((d) => mutation.mutate(d))}
        className="space-y-4 rounded-2xl bg-white dark:bg-gray-dark p-6"
      >
        <ModelDropdown
          value={form.watch("model")}
          onChange={(v) =>
            form.setValue("model", v, {
              shouldDirty: true,
              shouldValidate: true,
            })
          }
          error={form.formState.errors.model?.message}
        />
        <div>
          <label
            htmlFor="agent-instructions"
            className="block text-xs font-normal mb-1 text-gray-700 dark:text-gray-300"
          >
            Instructions (markdown)
          </label>
          <PromptEditor
            value={form.watch("instructions")}
            onChange={(v) =>
              form.setValue("instructions", v, {
                shouldDirty: true,
                shouldValidate: true,
              })
            }
          />
          {form.formState.errors.instructions && (
            <p role="alert" className="mt-1 text-sm text-error-500">
              {form.formState.errors.instructions.message}
            </p>
          )}
        </div>
        {serverError && (
          <p role="alert" className="text-sm text-error-500">
            {serverError}
          </p>
        )}
        <div className="flex gap-3">
          <button
            type="submit"
            disabled={!isDirty || mutation.isPending}
            className="rounded-lg bg-brand-500 hover:bg-brand-600 disabled:bg-gray-200 dark:disabled:bg-gray-700 disabled:cursor-not-allowed text-white font-semibold px-4 py-2 transition-colors min-h-11"
          >
            {mutation.isPending ? "Saving…" : "Save changes"}
          </button>
          <Link
            to="/agents"
            className="rounded-lg border border-gray-300 dark:border-gray-700 px-4 py-2 text-sm font-semibold text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors min-h-11 inline-flex items-center"
          >
            Cancel
          </Link>
        </div>
      </form>

      {blocker.state === "blocked" && (
        <ConfirmDialog
          title="Discard changes?"
          body={`Your edits to ${agent.display_name} will be lost.`}
          confirmLabel="Discard changes"
          cancelLabel="Cancel"
          destructive
          onConfirm={() => blocker.proceed?.()}
          onCancel={() => blocker.reset?.()}
        />
      )}
      {toastMessage && (
        <Toast
          message={toastMessage}
          onDismiss={() => setToastMessage(null)}
        />
      )}
    </div>
  );
}
