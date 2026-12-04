export interface EmptyStateProps {
  title?: string;
  subtitle?: string;
}

export function EmptyState({
  title = "All caught up",
  subtitle = "No transactions or alerts waiting for review.",
}: EmptyStateProps) {
  return (
    <div className="ri-state-card" role="status">
      <p className="ri-state-title">{title}</p>
      <p className="ri-state-text">{subtitle}</p>
    </div>
  );
}
