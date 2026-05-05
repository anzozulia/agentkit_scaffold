// services/admin-frontend/src/components/shared/ConfirmDialog.tsx
//
// Reusable confirm dialog for destructive actions (Phase 7 D-19 nav-away
// guard). Modal overlay with backdrop; Escape key closes (returns to
// cancel handler). Buttons: Cancel + Confirm; destructive variant uses
// error-500 fill on the confirm button.
//
// Body string is interpolated as React text content (T-07-13-04 mitigation
// — display_name is project-controlled but defense-in-depth never uses
// dangerouslySetInnerHTML).

import { useEffect } from "react";

type Props = {
  title: string;
  body: string;
  confirmLabel: string;
  cancelLabel?: string;
  destructive?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
};

export default function ConfirmDialog({
  title,
  body,
  confirmLabel,
  cancelLabel = "Cancel",
  destructive = false,
  onConfirm,
  onCancel,
}: Props) {
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCancel();
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [onCancel]);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
    >
      <div className="bg-white dark:bg-gray-dark rounded-2xl shadow-2xl max-w-md w-full p-6">
        <h2 className="text-base font-semibold leading-tight mb-2 text-gray-900 dark:text-gray-100">
          {title}
        </h2>
        <p className="text-sm text-gray-600 dark:text-gray-300 mb-6">{body}</p>
        <div className="flex justify-end gap-3">
          <button
            type="button"
            onClick={onCancel}
            className="rounded-lg border border-gray-300 dark:border-gray-700 px-4 py-2 text-sm font-semibold text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors min-h-11"
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            onClick={onConfirm}
            className={`rounded-lg px-4 py-2 text-sm font-semibold text-white transition-colors min-h-11 ${
              destructive
                ? "bg-error-500 hover:bg-error-600"
                : "bg-brand-500 hover:bg-brand-600"
            }`}
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
