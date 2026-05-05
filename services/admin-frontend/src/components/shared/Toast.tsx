// services/admin-frontend/src/components/shared/Toast.tsx
//
// Minimal success toast (Phase 7 D-19 save success). Auto-dismisses after
// autoDismissMs (default 5000); manual dismiss via X button. Positioned
// fixed bottom-right with z-50; aria-live=polite + role=status so screen
// readers announce updates.
//
// Message string is rendered as React text content (defense-in-depth
// against any backend-derived message).

import { CheckCircle2, X } from "lucide-react";
import { useEffect } from "react";

type Props = {
  message: string;
  onDismiss: () => void;
  autoDismissMs?: number;
};

export default function Toast({
  message,
  onDismiss,
  autoDismissMs = 5000,
}: Props) {
  useEffect(() => {
    const t = setTimeout(onDismiss, autoDismissMs);
    return () => clearTimeout(t);
  }, [onDismiss, autoDismissMs]);

  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed bottom-6 right-6 z-50 flex items-start gap-3 rounded-2xl bg-white dark:bg-gray-dark shadow-lg border border-success-500/30 p-4 max-w-sm"
    >
      <CheckCircle2
        className="w-5 h-5 text-success-500 flex-shrink-0 mt-0.5"
        aria-hidden
      />
      <div className="flex-1 text-sm text-gray-900 dark:text-gray-100">
        {message}
      </div>
      <button
        type="button"
        onClick={onDismiss}
        aria-label="Dismiss notification"
        className="text-gray-400 hover:text-gray-600 transition-colors min-w-11 min-h-11 inline-flex items-center justify-center"
      >
        <X className="w-4 h-4" />
      </button>
    </div>
  );
}
