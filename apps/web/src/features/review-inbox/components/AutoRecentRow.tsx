"use client";

import { useEffect, useState } from "react";
import { formatCurrency, formatDate } from "@/features/transactions/domain/transaction.service";
import { formatCategoryLabel } from "../domain/mappers";
import type { AutoRecentItem, Category } from "../domain/types";
import { CategoryPicker } from "./CategoryPicker";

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

  const amountText = `${item.isInflow ? "+" : "-"}${formatCurrency(
    item.amount,
    item.currency
  )}`;

  return (
    <article className="ri-row" aria-label={`Auto-categorized ${item.vendorRaw}`}>
      <div className="ri-row-top">
        <div className="ri-row-main">
          <div className="ri-meta">
            <span>{formatDate(item.recordDate)}</span>
            <span aria-hidden="true">·</span>
            <span>{formatCategoryLabel(item.categoryId, categories, item.categoryName)}</span>
            <span className="ri-badge-auto">auto</span>
          </div>
          <div className="ri-vendor">{item.vendorRaw}</div>
        </div>

        <div className="ri-row-right">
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
            id={`ri-auto-cat-${item.id}`}
            categories={categories}
            value={selectedCatId}
            onChange={(catId) => setSelectedCatId(catId)}
            disabled={busy}
          />
        </div>

        <div className="ri-controls-actions">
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
