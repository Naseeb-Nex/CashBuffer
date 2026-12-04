"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { rememberDefault, undoExpired } from "../domain/mappers";
import type { AutoRecentItem, Category, InboxItem } from "../domain/types";
import { reviewRepository } from "../infrastructure/review.repository";

export type ReviewTab = "review" | "auto";

export interface UndoBannerState {
  batchId: string;
  count: number;
  createdAtMs: number;
}

export function useReviewInbox() {
  const [items, setItems] = useState<InboxItem[]>([]);
  const [total, setTotal] = useState<number>(0);
  const [tab, setTab] = useState<ReviewTab>("review");
  const [autoItems, setAutoItems] = useState<AutoRecentItem[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [rememberMap, setRememberMap] = useState<Record<number, boolean>>({});
  const [selectedCategories, setSelectedCategories] = useState<Record<number, number>>({});
  const [undoState, setUndoState] = useState<UndoBannerState | null>(null);

  const syncRowMaps = useCallback((nextItems: InboxItem[]) => {
    setRememberMap((prev) => {
      const next: Record<number, boolean> = {};
      for (const item of nextItems) {
        if (item.kind === "tx") {
          next[item.id] = prev[item.id] ?? rememberDefault(item);
        }
      }
      return next;
    });
    setSelectedCategories((prev) => {
      const next: Record<number, number> = {};
      for (const item of nextItems) {
        if (item.kind === "tx") {
          if (prev[item.id] !== undefined) {
            next[item.id] = prev[item.id];
          } else if (item.suggestedCategoryId !== null) {
            next[item.id] = item.suggestedCategoryId;
          }
        }
      }
      return next;
    });
  }, []);

  const fetchInbox = useCallback(async () => {
    const res = await reviewRepository.fetchInbox();
    setItems(res.items);
    setTotal(res.total);
    syncRowMaps(res.items);
  }, [syncRowMaps]);

  const fetchAuto = useCallback(async () => {
    const list = await reviewRepository.fetchAutoRecent(50);
    setAutoItems(list);
  }, []);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [inboxRes, catList, autoList] = await Promise.all([
        reviewRepository.fetchInbox(),
        reviewRepository.fetchCategories(false),
        reviewRepository.fetchAutoRecent(50),
      ]);
      setItems(inboxRes.items);
      setTotal(inboxRes.total);
      syncRowMaps(inboxRes.items);
      setCategories(catList);
      setAutoItems(autoList);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load review inbox");
    } finally {
      setLoading(false);
    }
  }, [syncRowMaps]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const notSpendingCategory = useMemo(
    () => categories.find((c) => !c.isArchived && c.kind === "transfer") ?? null,
    [categories]
  );

  const activeUndo = useMemo(() => {
    if (!undoState || !undoState.batchId) return null;
    if (undoExpired(undoState.createdAtMs, Date.now())) return null;
    return undoState;
  }, [undoState]);

  const setRemember = useCallback((id: number, value: boolean) => {
    setRememberMap((prev) => ({ ...prev, [id]: value }));
  }, []);

  const setSelectedCategory = useCallback((id: number, categoryId: number) => {
    setSelectedCategories((prev) => ({ ...prev, [id]: categoryId }));
  }, []);

  const resolve = useCallback(
    async (id: number) => {
      const categoryId = selectedCategories[id];
      if (categoryId === undefined) return;

      const target = items.find((item) => item.kind === "tx" && item.id === id);
      const rememberVendor =
        rememberMap[id] ?? (target ? rememberDefault(target) : true);

      const previousItems = items;
      const previousTotal = total;
      setItems((prev) => prev.filter((item) => !(item.kind === "tx" && item.id === id)));
      setTotal((prev) => Math.max(0, prev - 1));
      setError(null);

      try {
        const res = await reviewRepository.resolveTx(id, {
          categoryId,
          rememberVendor,
        });
        if (res.batchId) {
          setUndoState({
            batchId: res.batchId,
            count: 1 + res.updatedPendingCount,
            createdAtMs: Date.now(),
          });
        }
        await fetchInbox();
      } catch (err: unknown) {
        setItems(previousItems);
        setTotal(previousTotal);
        setError(err instanceof Error ? err.message : "Failed to resolve transaction");
      }
    },
    [fetchInbox, items, rememberMap, selectedCategories, total]
  );

  const notSpending = useCallback(
    async (id: number) => {
      if (!notSpendingCategory) return;

      const previousItems = items;
      const previousTotal = total;
      setItems((prev) => prev.filter((item) => !(item.kind === "tx" && item.id === id)));
      setTotal((prev) => Math.max(0, prev - 1));
      setError(null);

      try {
        const res = await reviewRepository.resolveTx(id, {
          categoryId: notSpendingCategory.id,
          rememberVendor: false,
        });
        if (res.batchId) {
          setUndoState({
            batchId: res.batchId,
            count: 1 + res.updatedPendingCount,
            createdAtMs: Date.now(),
          });
        }
        await fetchInbox();
      } catch (err: unknown) {
        setItems(previousItems);
        setTotal(previousTotal);
        setError(err instanceof Error ? err.message : "Failed to mark transaction");
      }
    },
    [fetchInbox, items, notSpendingCategory, total]
  );

  const markHandled = useCallback(
    async (emailId: number) => {
      const previousItems = items;
      const previousTotal = total;
      setItems((prev) => prev.filter((item) => !(item.kind === "email" && item.id === emailId)));
      setTotal((prev) => Math.max(0, prev - 1));
      setError(null);

      try {
        await reviewRepository.resolveEmail(emailId);
        await fetchInbox();
      } catch (err: unknown) {
        setItems(previousItems);
        setTotal(previousTotal);
        setError(err instanceof Error ? err.message : "Failed to mark email handled");
      }
    },
    [fetchInbox, items, total]
  );

  const fixAuto = useCallback(
    async (txId: number, categoryId: number) => {
      setError(null);
      try {
        const res = await reviewRepository.resolveTx(txId, {
          categoryId,
          rememberVendor: true,
        });
        if (res.batchId) {
          setUndoState({
            batchId: res.batchId,
            count: 1 + res.updatedPendingCount,
            createdAtMs: Date.now(),
          });
        }
        await fetchAuto();
      } catch (err: unknown) {
        setError(err instanceof Error ? err.message : "Failed to update category");
      }
    },
    [fetchAuto]
  );

  const undo = useCallback(async () => {
    if (!activeUndo) return;
    setError(null);
    try {
      await reviewRepository.undoBatch(activeUndo.batchId);
      setUndoState(null);
      await Promise.all([fetchInbox(), fetchAuto()]);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to undo changes");
    }
  }, [activeUndo, fetchAuto, fetchInbox]);

  const dismissUndo = useCallback(() => {
    setUndoState(null);
  }, []);

  return {
    items,
    total,
    tab,
    setTab,
    autoItems,
    categories,
    loading,
    error,
    remember: rememberMap,
    setRemember,
    selectedCategory: selectedCategories,
    setSelectedCategory,
    notSpendingCategory,
    undoState: activeUndo,
    resolve,
    notSpending,
    markHandled,
    fixAuto,
    undo,
    dismissUndo,
    refresh,
  };
}
