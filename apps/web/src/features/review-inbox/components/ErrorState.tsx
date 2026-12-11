"use client";

import { Card } from "@/shared/infrastructure/components/ui";
import styles from "./ReviewInbox.module.css";

export interface ErrorStateProps {
  message: string;
  onRetry: () => void;
  retrying?: boolean;
}

export function ErrorState({ message, onRetry, retrying = false }: ErrorStateProps) {
  return (
    <Card className={styles.stateCard}>
      <div role="alert" className={styles.stateInner}>
        <p className={styles.stateTitle}>Could not load review inbox</p>
        <p className={styles.stateText}>{message}</p>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={onRetry}
          disabled={retrying}
        >
          {retrying ? "Retrying…" : "Retry"}
        </button>
      </div>
    </Card>
  );
}
