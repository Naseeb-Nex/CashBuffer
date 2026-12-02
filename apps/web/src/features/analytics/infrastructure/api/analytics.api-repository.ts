import { HttpClient, defaultHttpClient } from "@/shared/infrastructure/http-client";
import { AnalyticsOverview, Timeseries, CategoryBreakdown } from "../../domain/analytics.model";
import {
  BackendOverviewDto,
  BackendTimeseriesDto,
  BackendCategoryBreakdownDto,
  toDomainOverview,
  toDomainTimeseries,
  toDomainCategories,
} from "../mappers/analytics.mapper";

export class AnalyticsRepository {
  constructor(private readonly http: HttpClient = defaultHttpClient) {}

  async getOverview(params: { from: string; to: string; compare?: "prev" }): Promise<AnalyticsOverview> {
    const data = await this.http.get<BackendOverviewDto>("/analytics/overview", { params });
    return toDomainOverview(data);
  }

  async getTimeseries(params: { from: string; to: string; granularity: "day" | "week" | "month" }): Promise<Timeseries> {
    const data = await this.http.get<BackendTimeseriesDto>("/analytics/timeseries", { params });
    return toDomainTimeseries(data);
  }

  async getCategories(params: { from: string; to: string; direction: "in" | "out"; compare?: "prev" }): Promise<CategoryBreakdown> {
    const data = await this.http.get<BackendCategoryBreakdownDto>("/analytics/categories", {
      params: { ...params, direction: params.direction === "in" ? "inflow" : "outflow" },
    });
    return toDomainCategories(data);
  }
}

export const defaultAnalyticsRepository = new AnalyticsRepository();
