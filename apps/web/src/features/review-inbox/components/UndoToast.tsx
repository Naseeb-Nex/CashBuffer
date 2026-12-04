"use client";

import type { UndoBannerState } from "../hooks/useReviewInbox";

export interface UndoToastProps {
  undoState: UndoBannerState | null;
  onUndo: () => void;
  onDismiss: () => void;
  busy?: boolean;
}

export function UndoToast({
  undoState,
  onUndo,
  onDismiss,
  busy = false,
}: UndoToastProps) {
  return (
    <div className="ri-toast-region" aria-live="polite">
      {undoState && (
        <div className="ri-toast" role="status">
          <span className="ri-toast-text">
            Updated {undoState.count}{" "}
            {undoState.count === 1 ? "transaction" : "transactions"}
          </span>
          <div className="ri-toast-actions">
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={onUndo}
              disabled={busy}
            >
              Undo
            </button>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={onDismiss}
              disabled={busy}
              aria-label="Dismiss undo notification"
            >
              Dismiss
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
