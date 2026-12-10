import { AnalyticsOverview, Timeseries, CategoryBreakdown } from "../../domain/analytics.model";

export interface BackendPeriodDto {
  from: string;
  to: string;
}

export interface BackendOverviewDto {
  period: BackendPeriodDto;
  currency: string;
  currencies_seen: string[];
  mixed_currencies: boolean;
  totals: {
    inflow: number;
    outflow: number;
    net: number;
    savings_rate_pct: number | null;
    tx_count: number;
    avg_daily_spend: number;
  };
  previous: {
    inflow: number;
    outflow: number;
    net: number;
  } | null;
  delta: {
    inflow_pct: number | null;
    outflow_pct: number | null;
    net_pct: number | null;
  } | null;
  // API (app/services/analytics.py) nests it: { buffer: { all_time_net } }
  buffer?: { all_time_net: number };
  buffer_all_time_net?: number;
  projection: {
    days_elapsed: number;
    days_in_month: number;
    daily_run_rate: number;
    projected_outflow: number;
  } | null;
  review: {
    uncategorized_count: number;
    needs_review_count: number;
  };
  last_tx_date: string | null;
}

export interface BackendTimeseriesPointDto {
  date: string;
  inflow: number;
  outflow: number;
}

export interface BackendTimeseriesDto {
  granularity: "day" | "week" | "month";
  points: BackendTimeseriesPointDto[];
}

export interface BackendCategoryBreakdownItemDto {
  category_id: number | null;
  name: string;
  total: number;
  share_pct: number;
  count: number;
  previous_total: number | null;
}

export interface BackendCategoryBreakdownDto {
  items: BackendCategoryBreakdownItemDto[];
}

export function toDomainOverview(dto: BackendOverviewDto): AnalyticsOverview {
  return {
    period: dto.period,
    currency: dto.currency,
    currenciesSeen: dto.currencies_seen,
    mixedCurrencies: dto.mixed_currencies,
    totals: {
      inflow: dto.totals.inflow,
      outflow: dto.totals.outflow,
      net: dto.totals.net,
      savingsRatePct: dto.totals.savings_rate_pct,
      txCount: dto.totals.tx_count,
      avgDailySpend: dto.totals.avg_daily_spend,
    },
    previous: dto.previous ? { ...dto.previous } : null,
    delta: dto.delta ? {
      inflowPct: dto.delta.inflow_pct,
      outflowPct: dto.delta.outflow_pct,
      netPct: dto.delta.net_pct,
    } : null,
    bufferAllTimeNet: dto.buffer?.all_time_net ?? dto.buffer_all_time_net ?? 0,
    projection: dto.projection ? {
      daysElapsed: dto.projection.days_elapsed,
      daysInMonth: dto.projection.days_in_month,
      dailyRunRate: dto.projection.daily_run_rate,
      projectedOutflow: dto.projection.projected_outflow,
    } : null,
    review: {
      uncategorizedCount: dto.review.uncategorized_count,
      needsReviewCount: dto.review.needs_review_count,
    },
    lastTxDate: dto.last_tx_date,
  };
}

export function toDomainTimeseries(dto: BackendTimeseriesDto): Timeseries {
  return {
    granularity: dto.granularity,
    points: dto.points.map(p => ({
      date: p.date,
      inflow: p.inflow,
      outflow: p.outflow,
    })),
  };
}

export function toDomainCategories(dto: BackendCategoryBreakdownDto): CategoryBreakdown {
  return {
    items: dto.items.map(i => ({
      categoryId: i.category_id,
      name: i.name,
      total: i.total,
      sharePct: i.share_pct,
      count: i.count,
      previousTotal: i.previous_total,
    })),
  };
}
