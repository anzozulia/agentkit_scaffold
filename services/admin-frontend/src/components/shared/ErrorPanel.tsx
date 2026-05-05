// services/admin-frontend/src/components/shared/ErrorPanel.tsx
//
// Reusable error-state panel for any async surface that fails to load
// (TanStack Query error). Phase 7 D-35: per-panel triplet consumed by
// Dashboard (07-09), Conversations (07-10/11/12), and Agents (07-13/14).
//
// `message` is project-controlled copy ("Failed to load dashboard." /
// "Couldn't load this chart.") — NEVER echo backend `error.message`
// (T-07-09-02 info-disclosure mitigation). `onRetry` invokes the parent's
// query.refetch() for the retry button. Min-height 11 (44px) for the retry
// button satisfies UI-SPEC accessibility minimum tap-target.

import { AlertCircle } from "lucide-react";

type Props = {
  message: string;
  onRetry?: () => void;
};

export default function ErrorPanel({ message, onRetry }: Props) {
  return (
    <div
      role="alert"
      className="flex flex-col items-center justify-center gap-2 p-8 text-center"
    >
      <AlertCircle className="w-6 h-6 text-error-500" aria-hidden />
      <p className="text-sm text-gray-700 dark:text-gray-300">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="text-sm font-semibold text-brand-500 hover:text-brand-600 underline min-h-11"
        >
          Retry
        </button>
      )}
    </div>
  );
}
