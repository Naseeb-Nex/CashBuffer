"use client";

export interface ErrorStateProps {
  message: string;
  onRetry: () => void;
  retrying?: boolean;
}

export function ErrorState({ message, onRetry, retrying = false }: ErrorStateProps) {
  return (
    <div className="ri-state-card" role="alert">
      <p className="ri-state-title">Could not load review inbox</p>
      <p className="ri-state-text">{message}</p>
      <button
        type="button"
        className="btn btn-secondary btn-sm"
        onClick={onRetry}
        disabled={retrying}
      >
        {retrying ? "Retrying…" : "Retry"}
      </button>
    </div>
  );
}
