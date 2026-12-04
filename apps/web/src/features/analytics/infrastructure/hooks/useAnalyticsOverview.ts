import { useState, useEffect, useCallback } from "react";
import { AnalyticsOverview, PeriodKey } from "../../domain/analytics.model";
import { resolvePeriod } from "../../domain/period";
import { defaultAnalyticsRepository } from "../api/analytics.api-repository";
import { mockOverview } from "../fixtures/analytics.fixtures";

const USE_FIXTURES = process.env.NEXT_PUBLIC_ANALYTICS_FIXTURES === "1";

export function useAnalyticsOverview(initialPeriod: PeriodKey = "this-month") {
  const [periodKey, setPeriodKey] = useState<PeriodKey>(initialPeriod);
  const [overview, setOverview] = useState<AnalyticsOverview | null>(USE_FIXTURES ? mockOverview : null);
  const [loading, setLoading] = useState<boolean>(!USE_FIXTURES);
  const [error, setError] = useState<string | null>(null);

  const fetchOverview = useCallback(async () => {
    if (USE_FIXTURES) {
      setOverview(mockOverview);
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const { from, to } = resolvePeriod(periodKey, new Date());
      const data = await defaultAnalyticsRepository.getOverview({ from, to, compare: "prev" });
      setOverview(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to fetch analytics");
    } finally {
      setLoading(false);
    }
  }, [periodKey]);

  useEffect(() => {
    fetchOverview();
  }, [fetchOverview]);

  return { periodKey, setPeriod: setPeriodKey, overview, loading, error, refresh: fetchOverview };
}
