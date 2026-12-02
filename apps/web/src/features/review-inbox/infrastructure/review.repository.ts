import { ApiError } from "@/shared/domain/errors";
import { MockReviewRepository } from "./review.mock";
import { HttpClient, defaultHttpClient } from "@/shared/infrastructure/http-client";
import {
  type BackendAutoRecentResponseDto,
  type BackendCategoryDto,
  type BackendInboxResponseDto,
  type BackendResolveResultDto,
  type BackendRuleDto,
  type BackendUndoResultDto,
  mapAutoRecentResponse,
  mapCategory,
  mapInboxResponse,
  mapResolveResult,
  mapRule,
  mapUndoResult,
} from "../domain/mappers";
import type {
  AutoRecentItem,
  Category,
  InboxItemKind,
  InboxResponse,
  ResolveResult,
  Rule,
  UndoResult,
} from "../domain/types";

export interface FetchInboxParams {
  kind?: InboxItemKind | "all";
  reason?: string;
  limit?: number;
  offset?: number;
}

export interface ResolveTxInput {
  categoryId: number;
  rememberVendor?: boolean;
}

export interface UndoBatchResult extends UndoResult {
  alreadyUndone?: boolean;
}

export interface ListRulesParams {
  source?: string;
  q?: string;
  limit?: number;
  offset?: number;
}

export interface CreateRuleInput {
  vendorKey: string;
  isInflow: boolean;
  categoryId: number;
  applyToPending?: boolean;
}

export interface CreateRuleResult {
  rule: Rule;
  updatedCount: number;
  batchId: string | null;
}

export interface ReviewRepository {
  fetchInbox(params?: FetchInboxParams): Promise<InboxResponse>;
  resolveTx(id: number, input: ResolveTxInput): Promise<ResolveResult>;
  undoBatch(batchId: string): Promise<UndoBatchResult>;
  resolveEmail(id: number): Promise<{ resolved: boolean }>;
  fetchAutoRecent(limit?: number): Promise<AutoRecentItem[]>;
  fetchCategories(includeArchived?: boolean): Promise<Category[]>;
  listRules(params?: ListRulesParams): Promise<Rule[]>;
  createRule(input: CreateRuleInput): Promise<CreateRuleResult>;
  patchRule(id: number, input: { categoryId: number }): Promise<Rule>;
  deleteRule(id: number): Promise<{ status: string; deletedId: number }>;
}

interface BackendCreateRuleDto {
  rule: BackendRuleDto;
  updated_count: number;
  batch_id: string | null;
}

interface BackendDeleteRuleDto {
  status: string;
  deleted_id: number;
}

export class ApiReviewRepository implements ReviewRepository {
  constructor(private readonly http: HttpClient = defaultHttpClient) {}

  async fetchInbox(params: FetchInboxParams = {}): Promise<InboxResponse> {
    const query: Record<string, string | number | undefined> = {};
    if (params.kind !== undefined) query.kind = params.kind;
    if (params.reason !== undefined && params.reason !== "") query.reason = params.reason;
    if (params.limit !== undefined) query.limit = params.limit;
    if (params.offset !== undefined) query.offset = params.offset;

    const data = await this.http.get<BackendInboxResponseDto>("/review/inbox", {
      params: query,
    });
    return mapInboxResponse(data);
  }

  async resolveTx(id: number, input: ResolveTxInput): Promise<ResolveResult> {
    const payload: Record<string, unknown> = {
      category_id: input.categoryId,
    };
    if (input.rememberVendor !== undefined) {
      payload.remember_vendor = input.rememberVendor;
    }
    const data = await this.http.post<BackendResolveResultDto>(`/review/${id}/resolve`, payload);
    return mapResolveResult(data);
  }

  async undoBatch(batchId: string): Promise<UndoBatchResult> {
    try {
      const data = await this.http.post<BackendUndoResultDto>("/review/undo", {
        batch_id: batchId,
      });
      return mapUndoResult(data);
    } catch (err: unknown) {
      if (err instanceof ApiError && err.statusCode === 409) {
        return { revertedCount: 0, alreadyUndone: true };
      }
      throw err;
    }
  }

  async resolveEmail(id: number): Promise<{ resolved: boolean }> {
    return this.http.post<{ resolved: boolean }>(`/review/emails/${id}/resolve`, null);
  }

  async fetchAutoRecent(limit: number = 50): Promise<AutoRecentItem[]> {
    const data = await this.http.get<BackendAutoRecentResponseDto>("/review/auto-recent", {
      params: { limit },
    });
    return mapAutoRecentResponse(data).items;
  }

  async fetchCategories(includeArchived: boolean = false): Promise<Category[]> {
    const data = await this.http.get<BackendCategoryDto[]>("/categories", {
      params: { include_archived: includeArchived },
    });
    return (data || []).map(mapCategory);
  }

  async listRules(params: ListRulesParams = {}): Promise<Rule[]> {
    const query: Record<string, string | number | undefined> = {};
    if (params.source !== undefined && params.source !== "") query.source = params.source;
    if (params.q !== undefined && params.q !== "") query.q = params.q;
    if (params.limit !== undefined) query.limit = params.limit;
    if (params.offset !== undefined) query.offset = params.offset;

    const data = await this.http.get<BackendRuleDto[]>("/rules", { params: query });
    return (data || []).map(mapRule);
  }

  async createRule(input: CreateRuleInput): Promise<CreateRuleResult> {
    const data = await this.http.post<BackendCreateRuleDto>("/rules", {
      vendor_key: input.vendorKey,
      is_inflow: input.isInflow,
      category_id: input.categoryId,
      apply_to_pending: input.applyToPending ?? true,
    });
    return {
      rule: mapRule(data.rule),
      updatedCount: data.updated_count ?? 0,
      batchId: data.batch_id ?? null,
    };
  }

  async patchRule(id: number, input: { categoryId: number }): Promise<Rule> {
    const data = await this.http.patch<BackendRuleDto>(`/rules/${id}`, {
      category_id: input.categoryId,
    });
    return mapRule(data);
  }

  async deleteRule(id: number): Promise<{ status: string; deletedId: number }> {
    const data = await this.http.delete<BackendDeleteRuleDto>(`/rules/${id}`);
    return {
      status: data.status,
      deletedId: data.deleted_id,
    };
  }
}

export const reviewRepository: ReviewRepository =
  process.env.NEXT_PUBLIC_REVIEW_MOCK === "1"
    ? new MockReviewRepository()
    : new ApiReviewRepository();
