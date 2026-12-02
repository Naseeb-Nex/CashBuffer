"use client";

import { useState } from "react";
import {
  formatCurrency,
  formatDate,
} from "@/features/transactions/domain/transaction.service";
import { TRANSACTION_STATUS_OPTIONS } from "@/features/transactions/domain/referentials/transaction.referentials";
import { useTransactions } from "@/features/transactions/infrastructure/hooks/useTransactions";
import { TransactionStatus } from "@/features/transactions/domain/transaction.model";
import { useAnalyticsOverview } from "@/features/analytics/infrastructure/hooks/useAnalyticsOverview";
import { KpiStrip, PeriodSelect } from "@/features/analytics/ui/components";

export default function DashboardPage() {
  const {
    transactions,
    filter,
    setFilter,
    loading: txLoading,
    error: txError,
    refresh: txRefresh,
  } = useTransactions();
  
  const { overview, setPeriod, periodKey, loading: analyticsLoading, error: analyticsError, refresh: analyticsRefresh } = useAnalyticsOverview();

  const loading = txLoading || analyticsLoading;
  const error = txError || analyticsError;

  const refresh = () => {
    txRefresh();
    analyticsRefresh();
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Dashboard</h1>
        </div>
        <div style={{ display: 'flex', gap: 'var(--space-md)', alignItems: 'center' }}>
          <PeriodSelect current={periodKey} onChange={setPeriod} />
          <button onClick={() => refresh()} className="btn btn-secondary btn-sm" aria-label="Refresh financial data">
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div role="alert" className="alert-box">
          {error.message}
        </div>
      )}

      {overview?.mixedCurrencies && (
        <div className="alert-box">
          Mixed currencies detected. Transfers and credit-card bill payments are counted like any other transaction.
        </div>
      )}

      {overview ? <KpiStrip overview={overview} /> : <div className="dash-skeleton" style={{ height: '100px', marginBottom: 'var(--space-lg)' }} />}

      {(overview?.review.needsReviewCount ?? 0) + (overview?.review.uncategorizedCount ?? 0) > 0 && (
        <div className="alert-box" style={{ marginBottom: 'var(--space-md)' }}>
          <a href="/quarantine">{(overview?.review.needsReviewCount ?? 0) + (overview?.review.uncategorizedCount ?? 0)} transactions need review</a>
        </div>
      )}

      {/* Filter Bar */}
      <section style={{ display: "flex", gap: "var(--space-md)", flexWrap: "wrap", alignItems: "center", marginBottom: "var(--space-md)" }} aria-label="Transaction Filters">
        <input
          type="search"
          aria-label="Search transactions"
          placeholder="Search vendor..."
          className="filter-input"
          style={{ maxWidth: "260px" }}
          value={filter.search || ""}
          onChange={(e) => setFilter((prev) => ({ ...prev, search: e.target.value }))}
        />
        <select
          aria-label="Filter by status"
          className="filter-input"
          value={filter.status || "all"}
          onChange={(e) => {
            const val = e.target.value;
            setFilter((prev) => ({
              ...prev,
              status: val === "all" ? undefined : (val as TransactionStatus),
            }));
          }}
        >
          {TRANSACTION_STATUS_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value} style={{ background: "#000", color: "#fff" }}>{opt.label}</option>
          ))}
        </select>
        <span aria-live="polite" style={{ color: "var(--ink-muted)", fontSize: "var(--font-caption-size)", marginLeft: "auto" }}>
          {loading ? "Loading transactions..." : `${transactions.length} records`}
        </span>
      </section>

      {/* Transactions Table */}
      <div className="table-wrapper">
        <table>
          <thead>
            <tr>
              <th scope="col">Date</th>
              <th scope="col">Vendor</th>
              <th scope="col">Category</th>
              <th scope="col">Status</th>
              <th scope="col" style={{ textAlign: "right" }}>Amount</th>
            </tr>
          </thead>
          <tbody>
            {transactions.length === 0 ? (
              <tr>
                <td colSpan={5} style={{ textAlign: "center", padding: "2rem", color: "var(--text-dark-muted)" }}>
                  {loading ? "Fetching transactions from server..." : "No transactions found"}
                </td>
              </tr>
            ) : (
              transactions.map((tx) => {
                return (
                  <tr key={tx.id}>
                    <td>{formatDate(tx.recordDate)}</td>
                    <td style={{ fontWeight: 500 }}>{tx.vendorRaw}</td>
                    <td>{tx.categoryName ?? <span style={{ color: "var(--text-dark-muted)" }}>Unassigned</span>}</td>
                    <td>
                      <span className="badge">
                        {tx.status}
                      </span>
                    </td>
                    <td style={{ textAlign: "right", fontWeight: 500 }}>
                      {tx.isInflow ? "+" : "-"}
                      {formatCurrency(tx.amount, tx.currency)}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
      <p style={{ color: "var(--text-muted)", fontSize: "12px", marginTop: "var(--space-lg)" }}>
        Transfers and credit-card bill payments are counted like any other transaction.
      </p>
    </div>
  );
}
