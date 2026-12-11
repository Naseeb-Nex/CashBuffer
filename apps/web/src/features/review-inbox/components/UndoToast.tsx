"use client";

import type { UndoBannerState } from "../hooks/useReviewInbox";
import styles from "./ReviewInbox.module.css";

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
    <div className={styles.toastRegion} aria-live="polite">
      {undoState && (
        <div className={styles.toast} role="status">
          <span className={styles.toastText}>
            Updated {undoState.count}{" "}
            {undoState.count === 1 ? "transaction" : "transactions"}
          </span>
          <div className={styles.toastActions}>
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
