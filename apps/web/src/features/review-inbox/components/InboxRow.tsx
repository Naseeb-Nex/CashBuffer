"use client";

import { BigAmount } from "@/shared/infrastructure/components/ui";
import { formatDate } from "@/features/transactions/domain/transaction.service";
import { safeGmailUrl, senderLabel } from "../domain/mappers";
import type { Category, InboxItem } from "../domain/types";
import { CategoryPicker } from "./CategoryPicker";
import { ReasonChip } from "./ReasonChip";
import { RememberToggle } from "./RememberToggle";
import styles from "./ReviewInbox.module.css";

const CURRENCY_SYMBOLS: Record<string, string> = {
  INR: "₹",
  USD: "$",
  EUR: "€",
  GBP: "£",
};

export function currencySymbol(code?: string | null): string {
  const normalized = (code || "INR").toUpperCase();
  return CURRENCY_SYMBOLS[normalized] ?? `${normalized} `;
}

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
  const isInflow = Boolean(item.isInflow);
  const signedAmount =
    item.amount !== null
      ? isInflow
        ? Math.abs(item.amount)
        : -Math.abs(item.amount)
      : null;

  return (
    <article
      className={`nm-card ${styles.row}`}
      aria-label={`Review transaction ${vendorTitle}`}
    >
      <div className={styles.rowTop}>
        <div className={styles.rowMain}>
          <div className={styles.meta}>
            <span>{formatDate(item.date)}</span>
            <span aria-hidden="true">·</span>
            <span>{senderLabel(item)}</span>
            <ReasonChip reason={item.reason} />
          </div>
          <div className={styles.vendor}>{vendorTitle}</div>
          {showRawSubline && <div className={styles.vendorRaw}>{item.vendorRaw}</div>}
        </div>

        <div className={styles.rowRight}>
          {gmailUrl && (
            <a
              href={gmailUrl}
              target="_blank"
              rel="noopener noreferrer"
              className={styles.linkPill}
            >
              Open in Gmail
            </a>
          )}
          <div
            className={`${styles.amountWrap} ${
              signedAmount === null
                ? styles.amountEmpty
                : isInflow
                  ? styles.amountInflow
                  : styles.amountOutflow
            }`}
          >
            {signedAmount !== null ? (
              <BigAmount
                value={signedAmount}
                currency={currencySymbol(item.currency)}
                size="sm"
                showSign
              />
            ) : (
              "—"
            )}
          </div>
        </div>
      </div>

      <div className={styles.rowControls}>
        <div className={styles.controlsLeft}>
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

        <div className={styles.controlsActions}>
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
