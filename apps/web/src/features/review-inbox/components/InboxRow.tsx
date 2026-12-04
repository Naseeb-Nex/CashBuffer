"use client";

import { formatCurrency, formatDate } from "@/features/transactions/domain/transaction.service";
import { safeGmailUrl, senderLabel } from "../domain/mappers";
import type { Category, InboxItem } from "../domain/types";
import { CategoryPicker } from "./CategoryPicker";
import { ReasonChip } from "./ReasonChip";
import { RememberToggle } from "./RememberToggle";

export interface InboxRowProps {
  item: InboxItem;
  categories: Category[];
  selectedCategoryId: number | undefined;
  remember: boolean;
  notSpendingCategory: Category | null;
  onSelectCategory: (id: number, categoryId: number) => void;
  onToggleRemember: (id: number, checked: boolean) => void;
  onApprove: (id: number) => void;
  onNotSpending: (id: number) => void;
  busy?: boolean;
}

export function InboxRow({
  item,
  categories,
  selectedCategoryId,
  remember,
  notSpendingCategory,
  onSelectCategory,
  onToggleRemember,
  onApprove,
  onNotSpending,
  busy = false,
}: InboxRowProps) {
  const vendorTitle = item.vendorDisplay || item.vendorRaw || "Unknown vendor";
  const showRawSubline =
    Boolean(item.vendorDisplay) &&
    Boolean(item.vendorRaw) &&
    item.vendorDisplay !== item.vendorRaw;
  const gmailUrl = safeGmailUrl(item.emailUrl);
  const amountText =
    item.amount !== null
      ? `${item.isInflow ? "+" : "-"}${formatCurrency(item.amount, item.currency ?? "INR")}`
      : "—";

  return (
    <article className="ri-row" aria-label={`Review transaction ${vendorTitle}`}>
      <div className="ri-row-top">
        <div className="ri-row-main">
          <div className="ri-meta">
            <span>{formatDate(item.date)}</span>
            <span aria-hidden="true">·</span>
            <span>{senderLabel(item)}</span>
            <ReasonChip reason={item.reason} />
          </div>
          <div className="ri-vendor">{vendorTitle}</div>
          {showRawSubline && <div className="ri-vendor-raw">{item.vendorRaw}</div>}
        </div>

        <div className="ri-row-right">
          {gmailUrl && (
            <a
              href={gmailUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="ri-link"
            >
              Open in Gmail
            </a>
          )}
          <div
            className={`ri-amount ${
              item.isInflow ? "ri-amount--inflow" : "ri-amount--outflow"
            }`}
          >
            {amountText}
          </div>
        </div>
      </div>

      <div className="ri-row-controls">
        <div className="ri-controls-left">
          <CategoryPicker
            id={`ri-cat-${item.id}`}
            categories={categories}
            value={selectedCategoryId ?? ""}
            onChange={(catId) => onSelectCategory(item.id, catId)}
            disabled={busy}
          />
          <RememberToggle
            id={`ri-rem-${item.id}`}
            checked={remember}
            onChange={(checked) => onToggleRemember(item.id, checked)}
            isPerson={item.isPerson}
            disabled={busy}
          />
        </div>

        <div className="ri-controls-actions">
          {notSpendingCategory && (
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => onNotSpending(item.id)}
              disabled={busy}
            >
              Not spending
            </button>
          )}
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => onApprove(item.id)}
            disabled={busy || selectedCategoryId === undefined}
          >
            Approve
          </button>
        </div>
      </div>
    </article>
  );
}
