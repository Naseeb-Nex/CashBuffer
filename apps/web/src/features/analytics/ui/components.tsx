import React from "react";
import { AnalyticsOverview, PeriodKey } from "../domain/analytics.model";
import { formatCurrency } from "@/features/transactions/domain/transaction.service";
import {
  BigAmount,
  Card,
  CardHeader,
  GlassCard,
  IconArrowButton,
  Pill,
  Segmented,
} from "@/shared/infrastructure/components/ui";
import styles from "./components.module.css";

interface KpiCardProps {
  title: string;
  value: string | number;
  delta?: { value: number | null; type: "up" | "down" | "neutral" };
  caption?: string;
  hero?: boolean;
  amount?: { value: number; currency: string };
  className?: string;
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

export function KpiCard({
  title,
  value,
  delta,
  caption,
  hero = false,
  amount,
  className = "",
}: KpiCardProps) {
  const deltaPill = delta ? (
    delta.value !== null ? (
      <Pill
        trend={delta.value > 0 ? "up" : delta.value < 0 ? "down" : "neutral"}
        tone={hero ? "light" : "dark"}
      >
        {delta.value > 0 ? "+" : ""}
        {delta.value}%
      </Pill>
    ) : (
      <Pill tone={hero ? "light" : "dark"}>—</Pill>
    )
  ) : undefined;

  const content = (
    <>
      <CardHeader title={title} action={deltaPill} />
      <div className={styles.valueRow}>
        {amount ? (
          <BigAmount
            value={amount.value}
            currency={getCurrencySymbol(amount.currency)}
            size={hero ? "lg" : "md"}
          />
        ) : (
          <div className={styles.statValue}>{value}</div>
        )}
      </div>
      {caption &&
        (hero ? (
          <div className={styles.captionRow}>
            <Pill tone="light">{caption}</Pill>
          </div>
        ) : (
          <div className={styles.caption}>{caption}</div>
        ))}
    </>
  );

  if (hero) {
    return (
      <GlassCard className={`${styles.heroCard} ${className}`.trim()}>
        {content}
      </GlassCard>
    );
  }

  return (
    <Card className={`${styles.card} ${className}`.trim()}>{content}</Card>
  );
}

export function KpiStrip({ overview }: { overview: AnalyticsOverview }) {
  return (
    <div className={styles.kpiGrid}>
      <KpiCard
        title="Net cash buffer"
        value={formatCurrency(overview.bufferAllTimeNet, overview.currency)}
        amount={{ value: overview.bufferAllTimeNet, currency: overview.currency }}
        caption="all time"
        hero
      />
      <KpiCard
        title="Income"
        value={formatCurrency(overview.totals.inflow, overview.currency)}
        amount={{ value: overview.totals.inflow, currency: overview.currency }}
        delta={{ value: overview.delta?.inflowPct ?? null, type: "up" }}
      />
      <KpiCard
        title="Spend"
        value={formatCurrency(overview.totals.outflow, overview.currency)}
        amount={{ value: overview.totals.outflow, currency: overview.currency }}
        delta={{ value: overview.delta?.outflowPct ?? null, type: "down" }}
        caption={
          overview.projection?.projectedOutflow
            ? `Projected month-end ${formatCurrency(overview.projection.projectedOutflow, overview.currency)}`
            : undefined
        }
      />
      <KpiCard
        title="Savings rate"
        value={
          overview.totals.savingsRatePct !== null
            ? `${overview.totals.savingsRatePct}%`
            : "—"
        }
        caption="of income"
        className={styles.spanMobile}
      />
    </div>
  );
}

export function ReviewBanner({
  review,
}: {
  review?: AnalyticsOverview["review"];
}) {
  const count =
    (review?.needsReviewCount ?? 0) + (review?.uncategorizedCount ?? 0);
  if (count <= 0) return null;
  return (
    <Card elevated className={styles.reviewBanner}>
      <div className={styles.reviewContent}>
        <Pill trend="neutral">Review</Pill>
        <a href="/quarantine" className={styles.reviewLink}>
          {count} transactions need review
        </a>
      </div>
      <IconArrowButton
        href="/quarantine"
        ariaLabel={`${count} transactions need review`}
        size="sm"
      />
    </Card>
  );
}

interface PeriodSelectProps {
  current: PeriodKey;
  onChange: (period: PeriodKey) => void;
}

export function PeriodSelect({ current, onChange }: PeriodSelectProps) {
  const periods: { label: string; value: PeriodKey }[] = [
    { label: "This month", value: "this-month" },
    { label: "Last month", value: "last-month" },
    { label: "Last 3M", value: "last-3m" },
    { label: "Last 6M", value: "last-6m" },
    { label: "YTD", value: "ytd" },
  ];

  return (
    <Segmented
      options={periods}
      value={current}
      onChange={(val) => onChange(val as PeriodKey)}
      ariaLabel="Select analytics period"
      className={styles.periodSelect}
    />
  );
}
