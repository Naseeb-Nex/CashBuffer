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
        <div className="table-wrapper">
          <table>
            <thead>
              <tr style={{ fontSize: "var(--font-caption-size)", color: "var(--ink-muted)" }}>
                <th style={{ padding: "var(--space-xs)" }}>Time</th>
                <th style={{ padding: "var(--space-xs)" }}>Trigger</th>
                <th style={{ padding: "var(--space-xs)" }}>Status</th>
                <th style={{ padding: "var(--space-xs)" }}>Stats</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((run) => {
                const badge = getExecutionStatusBadge(run.status);
                return (
                  <tr key={run.id} style={{ borderTop: "1px solid var(--border)" }}>
                    <td style={{ padding: "var(--space-xs)" }}>
                      {formatFriendlyDateTime(run.startedAt)}
                    </td>
                    <td style={{ padding: "var(--space-xs)", textTransform: "capitalize" }}>
                      {run.trigger}
                    </td>
                    <td style={{ padding: "var(--space-xs)" }}>
                      <span className={`badge ${badge.badgeClass}`}>
                        {run.status}
                      </span>
                    </td>
                    <td style={{ padding: "var(--space-xs)", fontSize: "var(--font-caption-size)" }}>
                      {run.emailsChecked} emails, {run.transactionsAdded} txs
                      {run.unparsedCount > 0 && ` (${run.unparsedCount} unparsed)`}
                      {run.status === "failed" && run.errorMessage && (
                        <div style={{ color: "var(--error)", marginTop: "var(--space-xxs)" }}>
                          {run.errorKind}: {run.errorMessage}
                        </div>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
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
