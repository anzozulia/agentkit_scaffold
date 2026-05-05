// services/admin-frontend/src/components/agents/ModelDropdown.tsx
//
// Composes CustomDropdown for the Agent Edit page model selector.
// D-18 reconciliation (approach a): NOT a native select wrapper —
// the underlying CustomDropdown is a button + role=listbox component.
//
// Populated from useAvailableModels (Phase 6 D-44 / Pitfall #4 — no
// hardcoded model IDs). Disabled when loading or on error so the user
// can't submit a stale value. Field-level error renders below the
// dropdown using role=alert (Phase 6 D-42 / 422 model-not-allowed).

import CustomDropdown from "../form/CustomDropdown";
import { useAvailableModels } from "../../hooks/useAvailableModels";

type Props = {
  value: string;
  onChange: (next: string) => void;
  error?: string;
};

export default function ModelDropdown({ value, onChange, error }: Props) {
  const { data, isLoading, isError } = useAvailableModels();

  // Build options. While loading or on error the dropdown disables itself
  // and shows the appropriate placeholder.
  const options =
    data?.available_models.map((m) => ({ value: m, label: m })) ?? [];

  const placeholder = isLoading
    ? "Loading models…"
    : isError
      ? "Failed to load models"
      : "Select a model…";

  return (
    <div>
      <label
        htmlFor="agent-model"
        className="block text-xs font-normal mb-1 text-gray-700 dark:text-gray-300"
      >
        Model
      </label>
      <CustomDropdown
        id="agent-model"
        value={value}
        options={options}
        onChange={onChange}
        disabled={isLoading || isError || options.length === 0}
        error={error}
        placeholder={placeholder}
      />
      {error && (
        <p role="alert" className="mt-1 text-sm text-error-500">
          {error}
        </p>
      )}
    </div>
  );
}
