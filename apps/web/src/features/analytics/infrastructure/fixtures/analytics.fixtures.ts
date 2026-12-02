import { AnalyticsOverview, Timeseries, CategoryBreakdown } from "../../domain/analytics.model";

export const mockOverview: AnalyticsOverview = {
  period: { from: "2026-11-01", to: "2026-11-30" },
  currency: "INR",
  currenciesSeen: ["INR"],
  mixedCurrencies: false,
  totals: {
    inflow: 50000,
    outflow: 30000,
    net: 20000,
    savingsRatePct: 40,
    txCount: 15,
    avgDailySpend: 1000,
  },
  previous: { inflow: 45000, outflow: 35000, net: 10000 },
  delta: { inflowPct: 11.1, outflowPct: -14.3, netPct: 100 },
  bufferAllTimeNet: 150000,
  projection: {
    daysElapsed: 15,
    daysInMonth: 30,
    dailyRunRate: 1000,
    projectedOutflow: 30000,
  },
  review: { uncategorizedCount: 2, needsReviewCount: 1 },
  lastTxDate: "2026-11-15",
};

export const mockEmptyOverview: AnalyticsOverview = {
  period: { from: "2026-11-01", to: "2026-11-30" },
  currency: "INR",
  currenciesSeen: [],
  mixedCurrencies: false,
  totals: { inflow: 0, outflow: 0, net: 0, savingsRatePct: null, txCount: 0, avgDailySpend: 0 },
  previous: null,
  delta: null,
  bufferAllTimeNet: 0,
  projection: null,
  review: { uncategorizedCount: 0, needsReviewCount: 0 },
  lastTxDate: null,
};

export const mockTimeseries: Timeseries = {
  granularity: "day",
  points: [
    { date: "2026-11-01", inflow: 1000, outflow: 500 },
    { date: "2026-11-02", inflow: 0, outflow: 200 },
    { date: "2026-11-03", inflow: 0, outflow: 800 },
    { date: "2026-11-04", inflow: 5000, outflow: 0 },
    { date: "2026-11-05", inflow: 0, outflow: 100 },
    { date: "2026-11-06", inflow: 0, outflow: 300 },
  ],
};

export const mockCategories: CategoryBreakdown = {
  items: [
    { categoryId: 1, name: "Food", total: 10000, sharePct: 33.3, count: 5, previousTotal: 9000 },
    { categoryId: 2, name: "Rent", total: 20000, sharePct: 66.7, count: 1, previousTotal: 20000 },
  ],
};
