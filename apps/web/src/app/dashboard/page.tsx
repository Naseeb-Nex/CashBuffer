"use client";

import { useState } from "react";
import {
  formatCurrency,
  formatDate,
} from "@/features/transactions/domain/transaction.service";
import { TRANSACTION_STATUS_OPTIONS } from "@/features/transactions/domain/referentials/transaction.referentials";
import { useTransactions } from "@/features/transactions/infrastructure/hooks/useTransactions";
import { TransactionStatus } from "@/features/transactions/domain/transaction.model";

export default function DashboardPage() {
  const {
    transactions,
    summary,
    categories,
    filter,
    setFilter,
    loading,
    error,
    refresh,
  } = useTransactions();

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Expenses Dashboard</h1>
          <p className="page-subtitle">
            Household cash-flow tracking and categorization
          </p>
        </div>
        <button onClick={() => refresh()} className="btn btn-secondary btn-sm" aria-label="Refresh financial data">
          Refresh
        </button>
      </div>

      {error && (
        <div role="alert" className="alert-box">
          {error}
        </div>
      )}

      {/* KPI Cards */}
      <section aria-labelledby="summary-heading">
        <h2 id="summary-heading" className="sr-only">Financial Summary</h2>
        <div className="grid-stats">
          <div className="card">
            <div className="card-title">Net Cash Buffer</div>
            <div className="card-value">
              {summary ? formatCurrency(summary.netBuffer) : "-"}
            </div>
          </div>
          <div className="card">
            <div className="card-title">Total Inflow</div>
            <div className="card-value">
              {summary ? formatCurrency(summary.totalInflow) : "-"}
            </div>
          </div>
          <div className="card">
            <div className="card-title">Total Outflow</div>
            <div className="card-value">
              {summary ? formatCurrency(summary.totalOutflow) : "-"}
            </div>
          </div>
          <div className="card">
            <div className="card-title">Needs Review / Quarantined</div>
            <div className="card-value">
              {summary ? summary.uncategorizedCount : "-"}
            </div>
          </div>
        </div>
      </section>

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
                const category = categories.find((c) => c.id === tx.categoryId);
                return (
                  <tr key={tx.id}>
                    <td>{formatDate(tx.recordDate)}</td>
                    <td style={{ fontWeight: 500 }}>{tx.vendorRaw}</td>
                    <td>{category ? category.name : <span style={{ color: "var(--text-dark-muted)" }}>Unassigned</span>}</td>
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
    </div>
  );
}
