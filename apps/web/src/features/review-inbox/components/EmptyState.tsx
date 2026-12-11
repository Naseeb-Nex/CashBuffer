import { Card } from "@/shared/infrastructure/components/ui";
import styles from "./ReviewInbox.module.css";

export interface EmptyStateProps {
  title?: string;
  subtitle?: string;
}

export function EmptyState({
  title = "All caught up",
  subtitle = "No transactions or alerts waiting for review.",
}: EmptyStateProps) {
  return (
    <Card className={styles.stateCard}>
      <div role="status" className={styles.stateInner}>
        <p className={styles.stateTitle}>{title}</p>
        <p className={styles.stateText}>{subtitle}</p>
      </div>
    </Card>
  );
}
