export type PeriodKey = "this-month" | "last-month" | "last-3m" | "last-6m" | "ytd" | "custom";

export interface AnalyticsOverview {
  period: { from: string; to: string };
  currency: string;
  currenciesSeen: string[];
  mixedCurrencies: boolean;
  totals: {
  inflow: number;
  outflow: number;
  net: number;
  savingsRatePct: number | null;
  txCount: number;
  avgDailySpend: number;
  };
  previous: {
  inflow: number;
  outflow: number;
  net: number;
  } | null;
  delta: {
  inflowPct: number | null;
  outflowPct: number | null;
  netPct: number | null;
  } | null;
  bufferAllTimeNet: number;
  projection: {
  daysElapsed: number;
  daysInMonth: number;
  dailyRunRate: number;
  projectedOutflow: number;
  } | null;
  review: {
  uncategorizedCount: number;
  needsReviewCount: number;
  };
  lastTxDate: string | null;
}

export interface TimeseriesPoint {
  date: string;
  inflow: number;
  outflow: number;
}

export interface Timeseries {
  granularity: "day" | "week" | "month";
  points: TimeseriesPoint[];
}

export interface CategoryBreakdownItem {
  categoryId: number | null;
  name: string;
  total: number;
  sharePct: number;
  count: number;
  previousTotal: number | null;
}

export interface CategoryBreakdown {
  items: CategoryBreakdownItem[];
}
