"use client";

import { useMemo, useState } from "react";
import {
  formatCurrency,
  formatDate,
  formatSignedCurrency,
} from "@/features/transactions/domain/transaction.service";
import { TRANSACTION_STATUS_OPTIONS } from "@/features/transactions/domain/referentials/transaction.referentials";
import { useTransactions } from "@/features/transactions/infrastructure/hooks/useTransactions";
import { TransactionStatus } from "@/features/transactions/domain/transaction.model";
import { useAnalyticsOverview } from "@/features/analytics/infrastructure/hooks/useAnalyticsOverview";
import { PeriodSelect, ReviewBanner } from "@/features/analytics/ui/components";
import { formatCategoryLabel } from "@/features/review-inbox/domain/mappers";
import {
  BigAmount,
  Card,
  CardHeader,
  GlassCard,
  Pill,
  Segmented,
} from "@/shared/infrastructure/components/ui";
import { BarChart } from "@/shared/infrastructure/components/charts/BarChart";
import styles from "./Dashboard.module.css";

type FlowFilter = "all" | "income" | "spending";

const GAUGE_COLORS = [
  "var(--chart-6)",
  "var(--chart-7)",
  "var(--chart-1)",
  "var(--chart-5)",
];

const FLOW_OPTIONS = [
  { value: "all", label: "All" },
  { value: "income", label: "Income" },
  { value: "spending", label: "Spending" },
];

function formatErrorMessage(err: string | Error): string {
  return typeof err === "string" ? err : err.message;
}

function getCurrencySymbol(currency: string): string {
  try {
    const parts = new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: currency || "INR",
    }).formatToParts(0);
    return parts.find((part) => part.type === "currency")?.value ?? currency;
  } catch {
    return currency;
  }
}

function renderDeltaPill(pct: number | null | undefined, tone: "dark" | "light" = "dark") {
  if (pct === null || pct === undefined) {
    return <Pill tone={tone}>—</Pill>;
  }
  const trend = pct > 0 ? "up" : pct < 0 ? "down" : "neutral";
  return (
    <Pill trend={trend} tone={tone}>
      {Math.abs(pct)}%
    </Pill>
  );
}

function polarToCartesian(cx: number, cy: number, r: number, angleDeg: number) {
  const rad = (angleDeg * Math.PI) / 180;
  return {
    x: cx + r * Math.cos(rad),
    y: cy + r * Math.sin(rad),
  };
}

function describeArc(cx: number, cy: number, r: number, startAngle: number, endAngle: number) {
  const start = polarToCartesian(cx, cy, r, startAngle);
  const end = polarToCartesian(cx, cy, r, endAngle);
  const largeArc = Math.abs(endAngle - startAngle) > 180 ? 1 : 0;
  return `M ${start.x.toFixed(2)} ${start.y.toFixed(2)} A ${r} ${r} 0 ${largeArc} 1 ${end.x.toFixed(2)} ${end.y.toFixed(2)}`;
}

export default function DashboardPage() {
  const {
    transactions,
    summary,
    categories,
    filter,
    setFilter,
    loading: txLoading,
    error: txError,
    refresh: txRefresh,
  } = useTransactions();

  const {
    overview,
    setPeriod,
    periodKey,
    loading: analyticsLoading,
    error: analyticsError,
    refresh: analyticsRefresh,
  } = useAnalyticsOverview("this-month");

  const [flowFilter, setFlowFilter] = useState<FlowFilter>("all");

  const loading = txLoading || analyticsLoading;
  const error = txError || analyticsError;

  const refresh = () => {
    txRefresh();
    analyticsRefresh();
  };

  const currencyCode = overview?.currency || transactions[0]?.currency || "INR";
  const currencySymbol = getCurrencySymbol(currencyCode);

  const incomeTotal = overview?.totals.inflow ?? summary?.totalInflow ?? 0;
  const expenseTotal = overview?.totals.outflow ?? summary?.totalOutflow ?? 0;
  const balanceTotal = overview?.bufferAllTimeNet ?? summary?.netBuffer ?? 0;
  const periodNet = overview?.totals.net ?? 0;
  const savingsRatePct = overview?.totals.savingsRatePct ?? null;
  const projectedOutflow = overview?.projection?.projectedOutflow ?? null;
  const avgDailySpend = overview?.totals.avgDailySpend ?? 0;

  // Top spending categories derived from summary breakdown or loaded transactions
  const topSpending = useMemo(() => {
    const map = new Map<string, number>();

    if (summary?.categoryBreakdown && summary.categoryBreakdown.length > 0) {
      for (const item of summary.categoryBreakdown) {
        const amt = Math.abs(item.totalAmount);
        if (amt > 0) {
          const label = item.categoryName || "Uncategorized";
          map.set(label, (map.get(label) ?? 0) + amt);
        }
      }
    } else {
      for (const tx of transactions) {
        if (!tx.isInflow) {
          const label = formatCategoryLabel(tx.categoryId, categories) ?? "Uncategorized";
          const amt = Math.abs(tx.amount);
          if (amt > 0) {
            map.set(label, (map.get(label) ?? 0) + amt);
          }
        }
      }
    }

    const sorted = Array.from(map.entries())
      .map(([name, amount]) => ({ name, amount }))
      .sort((a, b) => b.amount - a.amount);

    const total = sorted.reduce((acc, item) => acc + item.amount, 0);
    if (total <= 0) {
      return { total: 0, items: [] as { name: string; amount: number; pct: number; color: string }[] };
    }

    const topFour = sorted.slice(0, 3);
    const rest = sorted.slice(3);
    if (rest.length === 1) {
      topFour.push(rest[0]);
    } else if (rest.length > 1) {
      topFour.push({
        name: "Other",
        amount: rest.reduce((acc, item) => acc + item.amount, 0),
      });
    }

    const items = topFour.map((item, idx) => ({
      name: item.name,
      amount: item.amount,
      pct: Math.max(1, Math.round((item.amount / total) * 100)),
      color: GAUGE_COLORS[idx % GAUGE_COLORS.length],
    }));

    return { total, items };
  }, [summary, transactions, categories]);

  // Gauge arc segments from -195deg to +15deg (210deg sweep)
  const gaugeSegments = useMemo(() => {
    const startSweep = -195;
    const totalSweep = 210;
    const gap = topSpending.items.length > 1 ? 4 : 0;
    let cursor = startSweep;

    return topSpending.items.map((item) => {
      const span = Math.max(6, (item.pct / 100) * totalSweep - gap);
      const segStart = cursor;
      const segEnd = Math.min(startSweep + totalSweep, segStart + span);
      cursor = segEnd + gap;
      return {
        ...item,
        d: describeArc(110, 108, 82, segStart, segEnd),
      };
    });
  }, [topSpending]);

  // Monthly stacked bars derived from transactions
  const budgetChart = useMemo(() => {
    if (transactions.length === 0) {
      return { labels: [] as string[], series: [] as { key: string; label: string; values: number[] }[] };
    }

    const buckets = new Map<
      string,
      { label: string; inflow: number; categorized: number; review: number; parsed: number }
    >();

    for (const tx of transactions) {
      const d = new Date(tx.recordDate);
      if (isNaN(d.getTime())) continue;
      const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
      const label = d.toLocaleDateString("en-US", { month: "short" });
      const entry = buckets.get(key) ?? { label, inflow: 0, categorized: 0, review: 0, parsed: 0 };
      const amt = Math.abs(tx.amount);
      if (tx.isInflow) {
        entry.inflow += amt;
      } else if (tx.status === "categorized") {
        entry.categorized += amt;
      } else if (tx.status === "needs_review") {
        entry.review += amt;
      } else {
        entry.parsed += amt;
      }
      buckets.set(key, entry);
    }

    const sortedKeys = Array.from(buckets.keys()).sort().slice(-6);
    const labels = sortedKeys.map((k) => buckets.get(k)!.label);

    return {
      labels,
      series: [
        { key: "categorized", label: "Categorized", values: sortedKeys.map((k) => Math.round(buckets.get(k)!.categorized)) },
        { key: "inflow", label: "Income", values: sortedKeys.map((k) => Math.round(buckets.get(k)!.inflow)) },
        { key: "review", label: "Needs review", values: sortedKeys.map((k) => Math.round(buckets.get(k)!.review)) },
        { key: "parsed", label: "Parsed", values: sortedKeys.map((k) => Math.round(buckets.get(k)!.parsed)) },
      ],
    };
  }, [transactions]);

  // Mini ascending bar sparkline for Total balance hero card
  const heroSparkBars = useMemo(() => {
    const sample = transactions.slice(0, 14).map((t) => Math.abs(t.amount)).reverse();
    if (sample.length === 0) {
      return [0.2, 0.35, 0.28, 0.45, 0.4, 0.55, 0.5, 0.68, 0.62, 0.8, 0.74, 0.95];
    }
    const max = Math.max(...sample, 1);
    return sample.map((v) => Math.max(0.18, v / max));
  }, [transactions]);

  // Client-side All / Income / Spending segmented filter
  const visibleTransactions = useMemo(() => {
    if (flowFilter === "income") return transactions.filter((tx) => tx.isInflow);
    if (flowFilter === "spending") return transactions.filter((tx) => !tx.isInflow);
    return transactions;
  }, [transactions, flowFilter]);

  return (
    <div className={styles.page}>
      {/* Compact Header Bar */}
      <div className={styles.topBar}>
        <div className={styles.titleGroup}>
          <h1 className={styles.pageTitle}>Dashboard</h1>
        </div>
        <div className={styles.topActions}>
          <PeriodSelect current={periodKey} onChange={setPeriod} />
          <button
            type="button"
            onClick={() => refresh()}
            className={styles.refreshBtn}
            aria-label="Refresh financial data"
          >
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div role="alert" className={styles.alertBanner}>
          <span>{formatErrorMessage(error)}</span>
          <button type="button" onClick={() => refresh()} className={styles.refreshBtn}>
            Retry
          </button>
        </div>
      )}

      {overview?.mixedCurrencies && (
        <div className={styles.infoBanner}>
          Amounts in more than one currency were found; totals show INR only.
        </div>
      )}

      <ReviewBanner review={overview?.review} />

      {/* 3-Column Bento Grid */}
      <div className={styles.bentoGrid}>
        {/* Left Column: Income, Expense, Top Spending Gauge */}
        <div className={styles.colLeft}>
          {analyticsLoading ? (
            <div className={styles.skeletonCard} aria-label="Loading analytics" />
          ) : (
            <>
              <Card className={styles.statCard}>
                <CardHeader
                  title="Income"
                  action={renderDeltaPill(overview?.delta?.inflowPct)}
                />
                <div className={styles.statAmountRow}>
                  <BigAmount value={incomeTotal} currency={currencySymbol} size="md" />
                </div>
              </Card>

              <Card className={styles.statCard}>
                <CardHeader
                  title="Expense"
                  action={renderDeltaPill(overview?.delta?.outflowPct)}
                />
                <div className={styles.statAmountRow}>
                  <BigAmount value={expenseTotal} currency={currencySymbol} size="md" />
                </div>
              </Card>
            </>
          )}

          <Card className={styles.spendingCard}>
            <CardHeader
              title="Top spending"
              actionHref="/analytics"
              actionAriaLabel="Open spending analytics"
            />
            {topSpending.items.length === 0 ? (
              <div className={styles.emptyState}>
                {loading ? "Loading spending..." : "No spending recorded"}
              </div>
            ) : (
              <>
                <div className={styles.gaugeWrap}>
                  <svg
                    viewBox="0 0 220 132"
                    className={styles.gaugeSvg}
                    role="img"
                    aria-label={`Top spending total ${formatCurrency(topSpending.total, currencyCode)}`}
                  >
                    <defs>
                      <linearGradient id="nmGaugeGlow" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="rgba(184, 216, 255, 0.22)" />
                        <stop offset="100%" stopColor="rgba(184, 216, 255, 0)" />
                      </linearGradient>
                    </defs>
                    <path
                      d={describeArc(110, 108, 82, -195, 15)}
                      fill="none"
                      stroke="rgba(255,255,255,0.06)"
                      strokeWidth="4"
                      strokeLinecap="round"
                    />
                    <path
                      d="M 88 46 A 64 64 0 0 1 132 46 L 118 82 L 102 82 Z"
                      fill="url(#nmGaugeGlow)"
                    />
                    {gaugeSegments.map((seg) => (
                      <path
                        key={seg.name}
                        d={seg.d}
                        fill="none"
                        stroke={seg.color}
                        strokeWidth="4"
                        strokeLinecap="round"
                      />
                    ))}
                  </svg>
                  <div className={styles.gaugeCenter}>
                    <BigAmount
                      value={topSpending.total}
                      currency={currencySymbol}
                      size="sm"
                    />
                  </div>
                </div>

                <div className={styles.categoryList}>
                  {topSpending.items.map((item) => (
                    <div key={item.name} className={styles.categoryRow}>
                      <span className={styles.categoryLabelGroup}>
                        <span
                          className={styles.categoryDot}
                          style={{ background: item.color }}
                          aria-hidden="true"
                        />
                        <span className={styles.categoryName}>{item.name}</span>
                      </span>
                      <span className={styles.categoryPct}>{item.pct}%</span>
                    </div>
                  ))}
                </div>
              </>
            )}
          </Card>
        </div>

        {/* Middle Column: Blue-Glass Total Balance Hero, Subcards, Budget Stacked Bars */}
        <div className={styles.colMid}>
          <GlassCard className={styles.heroCard}>
            <CardHeader
              title="Total balance"
              actionHref="/analytics"
              actionAriaLabel="Open balance analytics"
            />
            <div className={styles.heroAmountWrap}>
              <BigAmount value={balanceTotal} currency={currencySymbol} size="lg" />
            </div>
            <div className={styles.heroFooter}>
              <div className={styles.heroPills}>
                {renderDeltaPill(overview?.delta?.netPct, "light")}
                <Pill tone="light">
                  {formatSignedCurrency(periodNet, periodNet >= 0, currencyCode)}
                </Pill>
              </div>
              <svg
                viewBox="0 0 104 34"
                className={styles.heroSparkline}
                aria-hidden="true"
              >
                {heroSparkBars.map((ratio, idx) => {
                  const barW = 4;
                  const gap = 4.5;
                  const x = idx * (barW + gap);
                  const h = Math.max(4, Math.round(ratio * 32));
                  return (
                    <rect
                      key={idx}
                      x={x}
                      y={34 - h}
                      width={barW}
                      height={h}
                      rx={2}
                      fill="rgba(10, 10, 10, 0.55)"
                    />
                  );
                })}
              </svg>
            </div>
          </GlassCard>

          <div className={styles.midSubGrid}>
            <Card className={styles.goalCard}>
              <div
                className={styles.goalProgressBg}
                style={{
                  width: `${Math.min(100, Math.max(0, savingsRatePct ?? 0))}%`,
                }}
                aria-hidden="true"
              />
              <div className={styles.goalContent}>
                <CardHeader
                  title="Savings rate"
                  actionHref="/analytics"
                  actionAriaLabel="Open savings analytics"
                />
                <div className={styles.subCardValueRow}>
                  <span className="nm-big-amount nm-big-amount--sm">
                    {savingsRatePct !== null ? `${savingsRatePct}%` : "—"}
                  </span>
                  <span className={styles.subCardMuted}>of income</span>
                </div>
              </div>
            </Card>

            <Card className={styles.statCard}>
              <CardHeader
                title={projectedOutflow !== null ? "Projected" : "Daily avg"}
                actionHref="/analytics"
                actionAriaLabel="Open spend projection"
              />
              <div className={styles.subCardValueRow}>
                <BigAmount
                  value={projectedOutflow ?? avgDailySpend}
                  currency={currencySymbol}
                  size="sm"
                />
              </div>
            </Card>
          </div>

          <Card className={styles.budgetCard}>
            <CardHeader
              title="Budget"
              actionHref="/analytics"
              actionAriaLabel="Open cashflow breakdown"
            />
            <div className={styles.budgetChartWrap}>
              <BarChart
                series={budgetChart.series}
                labels={budgetChart.labels}
                mode="stacked"
                ariaLabel="Monthly cashflow and transaction status breakdown"
              />
            </div>
            {budgetChart.series.length > 0 && (
              <div className={styles.budgetLegend}>
                {budgetChart.series.map((s, idx) => (
                  <span key={s.key} className={styles.legendItem}>
                    <span
                      className={styles.legendDot}
                      style={{ background: `var(--chart-${idx + 1})` }}
                      aria-hidden="true"
                    />
                    {s.label}
                  </span>
                ))}
              </div>
            )}
          </Card>
        </div>

        {/* Right Column: Transaction History with All/Income/Spending Segmented */}
        <div className={styles.colRight}>
          <Card className={styles.txCard}>
            <CardHeader
              title="Transaction history"
              actionHref="/transactions"
              actionAriaLabel="View all transactions"
            />

            <div className={styles.txControls}>
              <div className={styles.txSegmentedRow}>
                <Segmented
                  options={FLOW_OPTIONS}
                  value={flowFilter}
                  onChange={(val) => setFlowFilter(val as FlowFilter)}
                  ariaLabel="Filter transactions by flow"
                />
              </div>

              <div className={styles.txFilterInputs} aria-label="Transaction Filters">
                <input
                  type="search"
                  aria-label="Search transactions"
                  placeholder="Search vendor..."
                  className={styles.searchInput}
                  value={filter.search || ""}
                  onChange={(e) => setFilter((prev) => ({ ...prev, search: e.target.value }))}
                />
                <select
                  aria-label="Filter by status"
                  className={styles.statusSelect}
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
                    <option
                      key={opt.value}
                      value={opt.value}
                      style={{ background: "#111111", color: "#f5f5f7" }}
                    >
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className={styles.txList}>
              {visibleTransactions.length === 0 ? (
                <div className={styles.emptyState}>
                  {loading
                    ? "Fetching transactions from server..."
                    : overview?.totals.txCount === 0
                      ? "No transactions in this period"
                      : "No transactions found"}
                </div>
              ) : (
                visibleTransactions.slice(0, 8).map((tx) => {
                  const categoryLabel = formatCategoryLabel(tx.categoryId, categories);
                  const initial = (tx.vendorRaw || "?").trim().charAt(0) || "?";
                  return (
                    <div key={tx.id} className={styles.txRow}>
                      <div className={styles.txLeft}>
                        <span className={styles.txAvatar} aria-hidden="true">
                          {initial}
                        </span>
                        <div className={styles.txMeta}>
                          <span className={styles.txVendor}>{tx.vendorRaw}</span>
                          <span className={styles.txSub}>
                            {tx.status !== "categorized" && (
                              <span
                                className={styles.txStatusDot}
                                title={tx.status}
                                aria-label={tx.status}
                              />
                            )}
                            <span>
                              {formatDate(tx.recordDate)} · {categoryLabel ?? "Unassigned"}
                            </span>
                          </span>
                        </div>
                      </div>
                      <div className={styles.txRight}>
                        <span
                          className={`${styles.txAmount} ${tx.isInflow ? styles.txAmountInflow : ""}`.trim()}
                        >
                          {formatSignedCurrency(tx.amount, tx.isInflow, tx.currency)}
                        </span>
                      </div>
                    </div>
                  );
                })
              )}
            </div>

            <div className={styles.txFooter}>
              <span className={styles.txCount} aria-live="polite">
                {loading
                  ? "Loading transactions..."
                  : `${visibleTransactions.length} records`}
              </span>
              <span className={styles.txFootnote}>
                Transfers and credit-card bill payments are counted like any other transaction.
              </span>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
