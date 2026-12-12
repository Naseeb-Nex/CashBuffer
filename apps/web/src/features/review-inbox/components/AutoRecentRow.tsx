"use client";

import { useEffect, useState } from "react";
import { BigAmount, Chip } from "@/shared/infrastructure/components/ui";
import { formatDate } from "@/features/transactions/domain/transaction.service";
import { formatCategoryLabel } from "../domain/mappers";
import type { AutoRecentItem, Category } from "../domain/types";
import { CategoryPicker } from "./CategoryPicker";
import { currencySymbol } from "./InboxRow";
import styles from "./ReviewInbox.module.css";

export interface AutoRecentRowProps {
  item: AutoRecentItem;
  categories: Category[];
  onFixAuto: (txId: number, categoryId: number) => void;
  busy?: boolean;
}

export function AutoRecentRow({
  item,
  categories,
  onFixAuto,
  busy = false,
}: AutoRecentRowProps) {
  const [selectedCatId, setSelectedCatId] = useState<number | "">(
    item.categoryId ?? ""
  );

  useEffect(() => {
    setSelectedCatId(item.categoryId ?? "");
  }, [item.categoryId]);

  const signedAmount = item.isInflow
    ? Math.abs(item.amount)
    : -Math.abs(item.amount);

  return (
    <article
      className={`nm-card ${styles.row}`}
      aria-label={`Auto-categorized ${item.vendorRaw}`}
    >
      <div className={styles.rowTop}>
        <div className={styles.rowMain}>
          <div className={styles.meta}>
            <span>{formatDate(item.recordDate)}</span>
            <span aria-hidden="true">·</span>
            <span>{formatCategoryLabel(item.categoryId, categories, item.categoryName)}</span>
            <Chip className={styles.chipInfo}>auto</Chip>
          </div>
          <div className={styles.vendor}>{item.vendorRaw}</div>
        </div>

        <div className={styles.rowRight}>
          <div
            className={`${styles.amountWrap} ${
              item.isInflow ? styles.amountInflow : styles.amountOutflow
            }`}
          >
            <BigAmount
              value={signedAmount}
              currency={currencySymbol(item.currency)}
              size="sm"
              showSign
            />
          </div>
        </div>
      </div>

      <div className={styles.rowControls}>
        <div className={styles.controlsLeft}>
          <CategoryPicker
            id={`ri-auto-cat-${item.id}`}
            categories={categories}
            value={selectedCatId}
            onChange={(catId) => setSelectedCatId(catId)}
            disabled={busy}
          />
        </div>

        <div className={styles.controlsActions}>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => {
              if (selectedCatId !== "") {
                onFixAuto(item.id, selectedCatId);
              }
            }}
            disabled={busy || selectedCatId === ""}
          >
            Fix
          </button>
        </div>
      </div>
    </article>
  );
}
