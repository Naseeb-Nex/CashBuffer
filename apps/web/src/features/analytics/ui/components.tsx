import React from 'react';
import { AnalyticsOverview, PeriodKey } from '../domain/analytics.model';
import { formatCurrency } from '@/features/transactions/domain/transaction.service';

interface KpiCardProps {
  title: string;
  value: string | number;
  delta?: { value: number | null; type: 'up' | 'down' | 'neutral' };
  caption?: string;
}

export function KpiCard({ title, value, delta, caption }: KpiCardProps) {
  return (
    <div className="dash-card">
      <div className="dash-card-title">{title}</div>
      <div className="dash-card-value">
        {value}
        {delta && delta.value !== null && (
          <span className={`dash-delta ${delta.value > 0 ? 'good' : 'bad'}`}>
            {delta.value > 0 ? '+' : ''}{delta.value}%
          </span>
        )}
        {delta && delta.value === null && <span className="dash-delta">—</span>}
      </div>
      {caption && <div className="dash-card-caption">{caption}</div>}
    </div>
  );
}

export function KpiStrip({ overview }: { overview: AnalyticsOverview }) {
  return (
    <div className="dash-kpi-strip">
      <KpiCard title="Net cash buffer" value={formatCurrency(overview.bufferAllTimeNet, overview.currency)} caption="all time" />
      <KpiCard title="Income" value={formatCurrency(overview.totals.inflow, overview.currency)} delta={{ value: overview.delta?.inflowPct ?? null, type: 'up' }} />
      <KpiCard title="Spend" value={formatCurrency(overview.totals.outflow, overview.currency)} delta={{ value: overview.delta?.outflowPct ?? null, type: 'down' }} caption={overview.projection?.projectedOutflow ? `Projected month-end ${formatCurrency(overview.projection.projectedOutflow, overview.currency)}` : undefined} />
      <KpiCard title="Savings rate" value={overview.totals.savingsRatePct !== null ? `${overview.totals.savingsRatePct}%` : '—'} caption="of income" />
    </div>
  );
}

export function ReviewBanner({ review }: { review?: AnalyticsOverview['review'] }) {
  const count = (review?.needsReviewCount ?? 0) + (review?.uncategorizedCount ?? 0);
  if (count <= 0) return null;
  return (
    <div className="alert-box dash-review-banner">
      <a href="/quarantine">{count} transactions need review</a>
    </div>
  );
}

interface PeriodSelectProps {
  current: PeriodKey;
  onChange: (period: PeriodKey) => void;
}

export function PeriodSelect({ current, onChange }: PeriodSelectProps) {
  const periods: { label: string; value: PeriodKey }[] = [
    { label: 'This month', value: 'this-month' },
    { label: 'Last month', value: 'last-month' },
    { label: 'Last 3M', value: 'last-3m' },
    { label: 'Last 6M', value: 'last-6m' },
    { label: 'YTD', value: 'ytd' },
  ];

  return (
    <div className="dash-period-select" role="radiogroup">
      {periods.map(p => (
        <button
          key={p.value}
          role="radio"
          className={current === p.value ? 'active' : ''}
          onClick={() => onChange(p.value)}
          aria-checked={current === p.value}
        >
          {p.label}
        </button>
      ))}
    </div>
  );
}
