import { useState, useEffect } from "react";
import { PeriodKey } from "../../domain/analytics.model";
import { resolvePeriod } from "../../domain/period";
import { defaultAnalyticsRepository } from "../api/analytics.api-repository";
import { mockOverview } from "../fixtures/analytics.fixtures";

const USE_FIXTURES = process.env.NEXT_PUBLIC_ANALYTICS_FIXTURES === "1";

export function useAnalyticsOverview(initialPeriod: PeriodKey = "this-month") {
  const [periodKey, setPeriodKey] = useState<PeriodKey>(initialPeriod);
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const fetchOverview = async () => {
    if (USE_FIXTURES) {
      setOverview(mockOverview as any);
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const { from, to } = resolvePeriod(periodKey, new Date());
      const data = await defaultAnalyticsRepository.getOverview({ from, to, compare: "prev" });
      setOverview(data as any);
    } catch (e) {
      setError(e instanceof Error ? e : new Error("Failed to fetch analytics"));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOverview();
  }, [periodKey]);

  return { periodKey, setPeriod: setPeriodKey, overview, loading, error, refresh: fetchOverview };
}
