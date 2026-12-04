import type { Transaction, TransactionStatus } from "@/features/transactions/domain/transaction.model";

export type CategoryKind = "spend" | "income" | "transfer" | "invest";

export interface Category {
  id: number;
  userId: string;
  name: string;
  kind: CategoryKind;
  parentId: number | null;
  sortOrder: number;
  isArchived: boolean;
  txCount: number;
}

export type RuleSource = "manual" | "learned" | "seed";

export interface Rule {
  id: number;
  vendorKey: string | null;
  display: string;
  isInflow: boolean;
  categoryId: number;
  categoryName: string;
  source: RuleSource;
  hitCount: number;
  lastHitAt: string | null;
  createdFromTxId: number | null;
  userId: string;
  vendorRegex: string | null;
  defaultCategoryId: number | null;
}

export type CategorySource = "rule" | "manual";

export type TxReviewReason = "new_vendor" | "no_vendor" | "first_credit" | "conflict";
export type InboxReason = TxReviewReason | "unparsed_email";

export interface ReviewTransaction extends Transaction {
  status: TransactionStatus;
  vendorKey: string | null;
  categorySource: CategorySource | null;
  ruleId: number | null;
  reviewReason: TxReviewReason | null;
}

export type InboxItemKind = "tx" | "email";

export interface InboxItem {
  kind: InboxItemKind;
  id: number;
  date: string;
  sender: string | null;
  source: string | null;
  vendorDisplay: string | null;
  vendorKey: string | null;
  vendorRaw: string | null;
  amount: number | null;
  currency: string | null;
  isInflow: boolean | null;
  isPerson: boolean;
  reason: InboxReason;
  emailUrl: string | null;
  suggestedCategoryId: number | null;
}

export interface InboxResponse {
  items: InboxItem[];
  total: number;
}

export interface AutoRecentItem extends ReviewTransaction {
  categoryName: string;
  emailUrl?: string | null;
}

export interface AutoRecentResponse {
  items: AutoRecentItem[];
}

export interface ResolveResult {
  transaction: ReviewTransaction;
  rule: Rule | null;
  updatedPendingCount: number;
  batchId: string | null;
}

export interface UndoResult {
  revertedCount: number;
}
