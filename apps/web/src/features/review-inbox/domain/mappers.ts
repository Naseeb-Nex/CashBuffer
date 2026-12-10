import type { TransactionStatus } from "@/features/transactions/domain/transaction.model";
import type {
  AutoRecentItem,
  AutoRecentResponse,
  Category,
  CategoryKind,
  CategorySource,
  InboxItem,
  InboxItemKind,
  InboxReason,
  InboxResponse,
  ResolveResult,
  ReviewTransaction,
  Rule,
  RuleSource,
  TxReviewReason,
  UndoResult,
} from "./types";

export const UNDO_WINDOW_MS = 10 * 60 * 1000;

export interface BackendCategoryDto {
  id: number;
  user_id: string;
  name: string;
  kind: CategoryKind;
  parent_id: number | null;
  sort_order: number;
  is_archived: boolean;
  tx_count: number;
}

export interface BackendRuleDto {
  id: number;
  vendor_key: string | null;
  display: string;
  is_inflow: boolean;
  category_id: number;
  category_name: string;
  source: RuleSource;
  hit_count: number;
  last_hit_at: string | null;
  created_from_tx_id: number | null;
  user_id: string;
  vendor_regex: string | null;
  default_category_id: number | null;
}

export interface BackendReviewTransactionDto {
  id: number;
  user_id: string;
  amount: number;
  currency: string;
  is_inflow: boolean;
  record_date: string;
  vendor_raw: string;
  category_id: number | null;
  status: TransactionStatus;
  vendor_key?: string | null;
  category_source?: CategorySource | null;
  rule_id?: number | null;
  review_reason?: TxReviewReason | null;
}

export interface BackendInboxItemDto {
  kind: InboxItemKind;
  id: number;
  date: string;
  sender: string | null;
  source: string | null;
  vendor_display: string | null;
  vendor_key: string | null;
  vendor_raw: string | null;
  amount: number | null;
  currency: string | null;
  is_inflow: boolean | null;
  is_person: boolean;
  reason: InboxReason;
  email_url: string | null;
  suggested_category_id: number | null;
}

export interface BackendInboxResponseDto {
  items: BackendInboxItemDto[];
  total: number;
}

export interface BackendAutoRecentItemDto extends BackendReviewTransactionDto {
  category_name: string;
  email_url?: string | null;
}

export interface BackendAutoRecentResponseDto {
  items: BackendAutoRecentItemDto[];
}

export interface BackendResolveResultDto {
  transaction: BackendReviewTransactionDto;
  rule: BackendRuleDto | null;
  updated_pending_count: number;
  batch_id: string | null;
}

export interface BackendUndoResultDto {
  reverted_count: number;
}

export function mapCategory(dto: BackendCategoryDto): Category {
  return {
    id: dto.id,
    userId: dto.user_id,
    name: dto.name,
    kind: dto.kind,
    parentId: dto.parent_id ?? null,
    sortOrder: dto.sort_order ?? 0,
    isArchived: Boolean(dto.is_archived),
    txCount: dto.tx_count ?? 0,
  };
}

export function mapRule(dto: BackendRuleDto): Rule {
  return {
    id: dto.id,
    vendorKey: dto.vendor_key ?? null,
    display: dto.display,
    isInflow: Boolean(dto.is_inflow),
    categoryId: dto.category_id,
    categoryName: dto.category_name,
    source: dto.source,
    hitCount: dto.hit_count ?? 0,
    lastHitAt: dto.last_hit_at ?? null,
    createdFromTxId: dto.created_from_tx_id ?? null,
    userId: dto.user_id,
    vendorRegex: dto.vendor_regex ?? null,
    defaultCategoryId: dto.default_category_id ?? null,
  };
}

export function mapReviewTransaction(dto: BackendReviewTransactionDto): ReviewTransaction {
  return {
    id: dto.id,
    userId: dto.user_id,
    amount: dto.amount,
    currency: dto.currency || "INR",
    isInflow: Boolean(dto.is_inflow),
    recordDate: dto.record_date,
    vendorRaw: dto.vendor_raw || "Unknown",
    categoryId: dto.category_id ?? null,
    status: dto.status,
    vendorKey: dto.vendor_key ?? null,
    categorySource: dto.category_source ?? null,
    ruleId: dto.rule_id ?? null,
    reviewReason: dto.review_reason ?? null,
  };
}

export function mapInboxItem(dto: BackendInboxItemDto): InboxItem {
  return {
    kind: dto.kind,
    id: dto.id,
    date: dto.date,
    sender: dto.sender ?? null,
    source: dto.source ?? null,
    vendorDisplay: dto.vendor_display ?? null,
    vendorKey: dto.vendor_key ?? null,
    vendorRaw: dto.vendor_raw ?? null,
    amount: dto.amount ?? null,
    currency: dto.currency ?? null,
    isInflow: dto.is_inflow ?? null,
    isPerson: Boolean(dto.is_person),
    reason: dto.reason,
    emailUrl: safeGmailUrl(dto.email_url),
    suggestedCategoryId: dto.suggested_category_id ?? null,
  };
}

export function mapInboxResponse(dto: BackendInboxResponseDto): InboxResponse {
  return {
    items: (dto.items ?? []).map(mapInboxItem),
    total: dto.total ?? 0,
  };
}

export function mapAutoRecentItem(dto: BackendAutoRecentItemDto): AutoRecentItem {
  const tx = mapReviewTransaction(dto);
  const item: AutoRecentItem = {
    ...tx,
    categoryName: dto.category_name,
  };
  if (dto.email_url !== undefined) {
    item.emailUrl = safeGmailUrl(dto.email_url);
  }
  return item;
}

export function mapAutoRecentResponse(dto: BackendAutoRecentResponseDto): AutoRecentResponse {
  return {
    items: (dto.items ?? []).map(mapAutoRecentItem),
  };
}

export function mapResolveResult(dto: BackendResolveResultDto): ResolveResult {
  return {
    transaction: mapReviewTransaction(dto.transaction),
    rule: dto.rule ? mapRule(dto.rule) : null,
    updatedPendingCount: dto.updated_pending_count ?? 0,
    batchId: dto.batch_id ?? null,
  };
}

export function mapUndoResult(dto: BackendUndoResultDto): UndoResult {
  return {
    revertedCount: dto.reverted_count ?? 0,
  };
}

const REASON_LABELS: Record<InboxReason, string> = {
  new_vendor: "New vendor",
  no_vendor: "No vendor name",
  first_credit: "First credit",
  conflict: "Conflict",
  unparsed_email: "Unparsed email",
};

export function reasonLabel(reason: InboxReason | string | null | undefined): string {
  if (!reason) return "Needs review";
  return (REASON_LABELS as Record<string, string>)[reason] ?? reason;
}

function humanizeSource(source: string | null | undefined): string | null {
  if (!source) return null;
  const parts = source
    .trim()
    .split(/[_-]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1).toLowerCase());
  return parts.length > 0 ? parts.join(" ") : null;
}

export function senderLabel(item: Pick<InboxItem, "sender" | "source">): string {
  const sender = item.sender?.trim();
  if (sender) return sender;
  return humanizeSource(item.source) ?? "Bank alert";
}

export function rememberDefault(item: Pick<InboxItem, "isPerson" | "vendorKey">): boolean {
  return !item.isPerson && item.vendorKey !== null && item.vendorKey !== "";
}

export function safeGmailUrl(url: string | null | undefined): string | null {
  if (!url) return null;
  try {
    const parsed = new URL(url);
    if (parsed.protocol === "https:" && parsed.hostname === "mail.google.com") {
      return parsed.toString();
    }
    return null;
  } catch {
    return null;
  }
}

export function formatCategoryLabel(
  categoryId: number | null | undefined,
  categories: Array<{ id: number; name: string; parentId: number | null }>,
  fallbackName?: string | null
): string | null {
  if (categoryId == null) return fallbackName ?? null;
  const cat = categories.find((c) => c.id === categoryId);
  if (!cat) return fallbackName ?? null;
  if (cat.parentId !== null) {
    const parent = categories.find((p) => p.id === cat.parentId);
    if (parent) return `${parent.name} > ${cat.name}`;
  }
  return cat.name;
}

export function undoExpired(createdAtMs: number, nowMs: number): boolean {
  return nowMs - createdAtMs >= UNDO_WINDOW_MS;
}
