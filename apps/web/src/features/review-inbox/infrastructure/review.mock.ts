import { ApiError } from "@/shared/domain/errors";
import { rememberDefault } from "../domain/mappers";
import type {
  AutoRecentItem,
  Category,
  InboxItem,
  InboxResponse,
  ResolveResult,
  ReviewTransaction,
  Rule,
} from "../domain/types";
import {
  INITIAL_MOCK_AUTO_RECENT,
  INITIAL_MOCK_CATEGORIES,
  INITIAL_MOCK_INBOX_ITEMS,
  INITIAL_MOCK_RULES,
  MOCK_USER_ID,
} from "./fixtures";
import type {
  CreateRuleInput,
  CreateRuleResult,
  FetchInboxParams,
  ListRulesParams,
  ResolveTxInput,
  ReviewRepository,
  UndoBatchResult,
} from "./review.repository";

interface MockBatchSnapshot {
  removedInboxItems: Array<{ item: InboxItem; index: number }>;
  previousAutoItems: Array<{ id: number; categoryId: number | null; categoryName: string }>;
  createdRuleId: number | null;
  revertedCount: number;
  undone: boolean;
}

function getMockStateOverride(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem("reviewMockState");
  } catch {
    return null;
  }
}

export class MockReviewRepository implements ReviewRepository {
  private inboxItems: InboxItem[] = INITIAL_MOCK_INBOX_ITEMS.map((item) => ({ ...item }));
  private autoRecent: AutoRecentItem[] = INITIAL_MOCK_AUTO_RECENT.map((item) => ({ ...item }));
  private categories: Category[] = INITIAL_MOCK_CATEGORIES.map((cat) => ({ ...cat }));
  private rules: Rule[] = INITIAL_MOCK_RULES.map((rule) => ({ ...rule }));
  private batches = new Map<string, MockBatchSnapshot>();
  private nextRuleId = 100;
  private nextBatchSeq = 1;

  async fetchInbox(params: FetchInboxParams = {}): Promise<InboxResponse> {
    const override = getMockStateOverride();
    if (override === "error") {
      throw new ApiError("Simulated review inbox error", 500);
    }
    if (override === "empty") {
      return { items: [], total: 0 };
    }

    let filtered = this.inboxItems;
    if (params.kind && params.kind !== "all") {
      filtered = filtered.filter((item) => item.kind === params.kind);
    }
    if (params.reason) {
      filtered = filtered.filter((item) => item.reason === params.reason);
    }

    const total = filtered.length;
    const offset = params.offset ?? 0;
    const limit = params.limit ?? 50;
    return {
      items: filtered.slice(offset, offset + limit).map((item) => ({ ...item })),
      total,
    };
  }

  async resolveTx(id: number, input: ResolveTxInput): Promise<ResolveResult> {
    const category = this.categories.find((c) => c.id === input.categoryId);
    if (!category) {
      throw new ApiError("Category not found", 400);
    }

    const inboxIndex = this.inboxItems.findIndex((item) => item.kind === "tx" && item.id === id);
    const autoItem = this.autoRecent.find((item) => item.id === id);

    if (inboxIndex === -1 && !autoItem) {
      const dummyTx: ReviewTransaction = {
        id,
        userId: MOCK_USER_ID,
        amount: 0,
        currency: "INR",
        isInflow: false,
        recordDate: new Date().toISOString().slice(0, 10),
        vendorRaw: "Unknown",
        categoryId: input.categoryId,
        status: "categorized",
        vendorKey: null,
        categorySource: "manual",
        ruleId: null,
        reviewReason: null,
      };
      return {
        transaction: dummyTx,
        rule: null,
        updatedPendingCount: 0,
        batchId: null,
      };
    }

    if (inboxIndex === -1 && autoItem) {
      if (autoItem.categoryId === input.categoryId && !input.rememberVendor) {
        return {
          transaction: { ...autoItem },
          rule: null,
          updatedPendingCount: 0,
          batchId: null,
        };
      }
      const batchId = `mock-batch-${this.nextBatchSeq++}`;
      const previousAutoItems = [
        { id: autoItem.id, categoryId: autoItem.categoryId, categoryName: autoItem.categoryName },
      ];
      autoItem.categoryId = category.id;
      autoItem.categoryName = category.name;
      autoItem.categorySource = "manual";

      let createdRule: Rule | null = null;
      if (input.rememberVendor && autoItem.vendorKey) {
        createdRule = {
          id: this.nextRuleId++,
          vendorKey: autoItem.vendorKey,
          display: autoItem.vendorRaw,
          isInflow: autoItem.isInflow,
          categoryId: category.id,
          categoryName: category.name,
          source: "manual",
          hitCount: 1,
          lastHitAt: new Date().toISOString(),
          createdFromTxId: autoItem.id,
          userId: MOCK_USER_ID,
          vendorRegex: null,
          defaultCategoryId: category.id,
        };
        this.rules.unshift(createdRule);
        autoItem.ruleId = createdRule.id;
      }

      this.batches.set(batchId, {
        removedInboxItems: [],
        previousAutoItems,
        createdRuleId: createdRule ? createdRule.id : null,
        revertedCount: 1,
        undone: false,
      });

      return {
        transaction: { ...autoItem },
        rule: createdRule,
        updatedPendingCount: 0,
        batchId,
      };
    }

    const target = this.inboxItems[inboxIndex];
    const shouldRemember =
      input.rememberVendor !== undefined ? input.rememberVendor : rememberDefault(target);

    let createdRule: Rule | null = null;
    if (shouldRemember && target.vendorKey) {
      createdRule = {
        id: this.nextRuleId++,
        vendorKey: target.vendorKey,
        display: target.vendorDisplay || target.vendorRaw || target.vendorKey,
        isInflow: Boolean(target.isInflow),
        categoryId: category.id,
        categoryName: category.name,
        source: "manual",
        hitCount: 1,
        lastHitAt: new Date().toISOString(),
        createdFromTxId: target.id,
        userId: MOCK_USER_ID,
        vendorRegex: null,
        defaultCategoryId: category.id,
      };
      this.rules.unshift(createdRule);
    }

    const removedInboxItems: Array<{ item: InboxItem; index: number }> = [];
    const remaining: InboxItem[] = [];
    let updatedPendingCount = 0;

    this.inboxItems.forEach((item, idx) => {
      if (item.kind === "tx" && item.id === target.id) {
        removedInboxItems.push({ item, index: idx });
        return;
      }
      if (
        shouldRemember &&
        target.vendorKey &&
        item.kind === "tx" &&
        item.vendorKey === target.vendorKey &&
        Boolean(item.isInflow) === Boolean(target.isInflow)
      ) {
        removedInboxItems.push({ item, index: idx });
        updatedPendingCount += 1;
        return;
      }
      remaining.push(item);
    });

    this.inboxItems = remaining;
    if (createdRule) {
      createdRule.hitCount = 1 + updatedPendingCount;
    }

    const batchId = `mock-batch-${this.nextBatchSeq++}`;
    this.batches.set(batchId, {
      removedInboxItems,
      previousAutoItems: [],
      createdRuleId: createdRule ? createdRule.id : null,
      revertedCount: removedInboxItems.length,
      undone: false,
    });

    const resolvedTx: ReviewTransaction = {
      id: target.id,
      userId: MOCK_USER_ID,
      amount: target.amount ?? 0,
      currency: target.currency ?? "INR",
      isInflow: Boolean(target.isInflow),
      recordDate: target.date.slice(0, 10),
      vendorRaw: target.vendorRaw ?? target.vendorDisplay ?? "Unknown",
      categoryId: category.id,
      status: "categorized",
      vendorKey: target.vendorKey,
      categorySource: "manual",
      ruleId: createdRule ? createdRule.id : null,
      reviewReason: null,
    };

    return {
      transaction: resolvedTx,
      rule: createdRule,
      updatedPendingCount,
      batchId,
    };
  }

  async undoBatch(batchId: string): Promise<UndoBatchResult> {
    const batch = this.batches.get(batchId);
    if (!batch) {
      throw new ApiError("Batch not found", 404);
    }
    if (batch.undone) {
      return { revertedCount: 0, alreadyUndone: true };
    }

    batch.undone = true;

    const restored = [...this.inboxItems];
    const sorted = [...batch.removedInboxItems].sort((a, b) => a.index - b.index);
    for (const entry of sorted) {
      const insertAt = Math.min(entry.index, restored.length);
      restored.splice(insertAt, 0, entry.item);
    }
    this.inboxItems = restored;

    for (const prev of batch.previousAutoItems) {
      const auto = this.autoRecent.find((item) => item.id === prev.id);
      if (auto) {
        auto.categoryId = prev.categoryId;
        auto.categoryName = prev.categoryName;
      }
    }

    if (batch.createdRuleId !== null) {
      this.rules = this.rules.filter((r) => r.id !== batch.createdRuleId);
    }

    return { revertedCount: batch.revertedCount };
  }

  async resolveEmail(id: number): Promise<{ resolved: boolean }> {
    const exists = this.inboxItems.some((item) => item.kind === "email" && item.id === id);
    if (!exists) {
      throw new ApiError("Email item not found", 404);
    }
    this.inboxItems = this.inboxItems.filter((item) => !(item.kind === "email" && item.id === id));
    return { resolved: true };
  }

  async fetchAutoRecent(limit: number = 50): Promise<AutoRecentItem[]> {
    return this.autoRecent.slice(0, limit).map((item) => ({ ...item }));
  }

  async fetchCategories(includeArchived: boolean = false): Promise<Category[]> {
    const list = includeArchived
      ? this.categories
      : this.categories.filter((c) => !c.isArchived);
    return list.map((c) => ({ ...c }));
  }

  async listRules(params: ListRulesParams = {}): Promise<Rule[]> {
    let list = this.rules;
    if (params.source) {
      list = list.filter((r) => r.source === params.source);
    }
    if (params.q) {
      const q = params.q.toLowerCase();
      list = list.filter(
        (r) =>
          r.display.toLowerCase().includes(q) ||
          (r.vendorKey && r.vendorKey.toLowerCase().includes(q))
      );
    }
    const offset = params.offset ?? 0;
    const limit = params.limit ?? 100;
    return list.slice(offset, offset + limit).map((r) => ({ ...r }));
  }

  async createRule(input: CreateRuleInput): Promise<CreateRuleResult> {
    const category = this.categories.find((c) => c.id === input.categoryId);
    if (!category) {
      throw new ApiError("Category not found", 400);
    }
    const rule: Rule = {
      id: this.nextRuleId++,
      vendorKey: input.vendorKey,
      display: input.vendorKey,
      isInflow: input.isInflow,
      categoryId: category.id,
      categoryName: category.name,
      source: "manual",
      hitCount: 0,
      lastHitAt: null,
      createdFromTxId: null,
      userId: MOCK_USER_ID,
      vendorRegex: null,
      defaultCategoryId: category.id,
    };
    this.rules.unshift(rule);
    return { rule, updatedCount: 0, batchId: null };
  }

  async patchRule(id: number, input: { categoryId: number }): Promise<Rule> {
    const rule = this.rules.find((r) => r.id === id);
    const category = this.categories.find((c) => c.id === input.categoryId);
    if (!rule || !category) {
      throw new ApiError("Not found", 404);
    }
    rule.categoryId = category.id;
    rule.categoryName = category.name;
    rule.source = "manual";
    return { ...rule };
  }

  async deleteRule(id: number): Promise<{ status: string; deletedId: number }> {
    this.rules = this.rules.filter((r) => r.id !== id);
    return { status: "success", deletedId: id };
  }
}
