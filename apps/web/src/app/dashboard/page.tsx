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
import { KpiStrip, PeriodSelect, ReviewBanner } from "@/features/analytics/ui/components";
import { formatCategoryLabel } from "@/features/review-inbox/domain/mappers";

function formatErrorMessage(err: string | Error): string {
  return typeof err === "string" ? err : err.message;
}

export default function DashboardPage() {
  const {
    transactions,
    categories,
    filter,
    setFilter,
    loading: txLoading,
    error: txError,
    refresh: txRefresh,
  } = useTransactions();
  
  const { overview, setPeriod, periodKey, loading: analyticsLoading, error: analyticsError, refresh: analyticsRefresh } = useAnalyticsOverview("this-month");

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
        <div className="dash-header-actions">
          <PeriodSelect current={periodKey} onChange={setPeriod} />
          <button onClick={() => refresh()} className="btn btn-secondary btn-sm" aria-label="Refresh financial data">
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div role="alert" className="alert-box dash-error-banner">
          <span>{formatErrorMessage(error)}</span>
          <button type="button" onClick={() => refresh()} className="btn btn-secondary btn-sm">
            Retry
          </button>
        </div>
      )}

      {overview?.mixedCurrencies && (
        <div className="alert-box">
          Amounts in more than one currency were found; totals show INR only.
        </div>
      )}

      {analyticsLoading ? (
        <div className="dash-skeleton dash-kpi-skeleton" aria-label="Loading analytics" />
      ) : overview ? (
        <>
          <KpiStrip overview={overview} />
          {overview.totals.txCount === 0 && (
            <div className="dash-empty-state">No transactions in this period</div>
          )}
        </>
      ) : null}

      <ReviewBanner review={overview?.review} />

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
                const categoryLabel = formatCategoryLabel(tx.categoryId, categories);
                return (
                  <tr key={tx.id}>
                    <td>{formatDate(tx.recordDate)}</td>
                    <td style={{ fontWeight: 500 }}>{tx.vendorRaw}</td>
                    <td>{categoryLabel ?? <span style={{ color: "var(--text-dark-muted)" }}>Unassigned</span>}</td>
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
      <p className="dash-footnote">
        Transfers and credit-card bill payments are counted like any other transaction.
      </p>
    </div>
  );
}
