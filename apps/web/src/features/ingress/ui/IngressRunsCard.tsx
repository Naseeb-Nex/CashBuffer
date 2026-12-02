"use client";

import {
  formatFriendlyDateTime,
  getExecutionStatusBadge,
} from "@/features/ingress/domain/ingress.service";
import { IngressRun } from "@/features/ingress/domain/ingress.model";

interface IngressRunsCardProps {
  runs: IngressRun[];
  total: number;
  loading: boolean;
  onLoadMore: () => void;
}

const FAILED_BADGE_STYLE = {
  color: "#fca5a5",
  borderColor: "#ef4444",
  background: "rgba(239, 68, 68, 0.15)",
};

export function IngressRunsCard({ runs, total, loading, onLoadMore }: IngressRunsCardProps) {
  return (
    <div className="card" aria-labelledby="card-logs-heading">
      <div className="card-title" id="card-logs-heading" style={{ marginBottom: "var(--space-md)" }}>
        Activity Logs
      </div>
      {runs.length === 0 && !loading && (
        <div className="settings-placeholder-box">
          <p style={{ margin: 0, fontSize: "var(--font-body-sm-size)", color: "var(--ink)" }}>
            No checks yet.
          </p>
        </div>
      )}
      {runs.length > 0 && (
        <ul style={{ listStyle: "none", margin: 0, padding: 0 }}>
          {runs.map((run) => {
            const badge = getExecutionStatusBadge(run.status);
            return (
              <li
                key={run.id}
                style={{ padding: "var(--space-sm) 0", borderTop: "1px solid var(--border)" }}
              >
                {/* Stacked rows wrap on narrow screens instead of clipping a table. */}
                <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: "var(--space-xs) var(--space-sm)" }}>
                  <span>{formatFriendlyDateTime(run.startedAt)}</span>
                  <span style={{ color: "var(--ink-muted)", fontSize: "var(--font-caption-size)" }}>
                    {run.trigger === "manual" ? "Manual" : "Scheduled"}
                  </span>
                  <span
                    className={`badge ${badge.badgeClass}`}
                    style={run.status === "failed" ? FAILED_BADGE_STYLE : undefined}
                  >
                    {run.status}
                  </span>
                </div>
                <div style={{ marginTop: "var(--space-xxs)", fontSize: "var(--font-caption-size)", color: "var(--ink-muted)" }}>
                  {run.emailsChecked} emails, {run.transactionsAdded} txs
                  {run.unparsedCount > 0 && ` (${run.unparsedCount} unparsed)`}
                </div>
                {run.status === "failed" && run.errorKind && (
                  <div style={{ marginTop: "var(--space-xxs)", fontSize: "var(--font-caption-size)", color: "#fca5a5" }}>
                    {run.errorKind}
                    {run.errorMessage ? `: ${run.errorMessage}` : ""}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
      {runs.length < total && (
        <button
          className="btn btn-secondary btn-sm"
          style={{ marginTop: "var(--space-md)" }}
          onClick={onLoadMore}
          disabled={loading}
        >
          {loading ? "Loading..." : "Load more"}
        </button>
      )}
    </div>
  );
}
