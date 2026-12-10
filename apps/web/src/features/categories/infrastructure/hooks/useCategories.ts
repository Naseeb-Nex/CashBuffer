"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  type Category,
  type CategoryKind,
  buildCategoryTree,
  extractCategoryApiError,
} from "../../domain/categories.model";
import {
  type CreateCategoryInput,
  type UpdateCategoryInput,
  defaultCategoriesRepository,
} from "../api/categories.repository";

export function useCategories() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  const [search, setSearch] = useState<string>("");
  const [kindFilter, setKindFilter] = useState<CategoryKind | "all">("all");
  const [showArchived, setShowArchived] = useState<boolean>(false);

  const refresh = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      // Always fetch including archived so showArchived toggles instantaneously
      // and parent lookups work reliably.
      const data = await defaultCategoriesRepository.list(true);
      setCategories(data);
    } catch (err: unknown) {
      setLoadError(extractCategoryApiError(err, "Failed to load categories"));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const groups = useMemo(
    () =>
      buildCategoryTree(categories, {
        search,
        kind: kindFilter,
        showArchived,
      }),
    [categories, search, kindFilter, showArchived]
  );

  const createCategory = useCallback(
    async (input: CreateCategoryInput): Promise<Category> => {
      setActionError(null);
      const created = await defaultCategoriesRepository.create(input);
      await refresh();
      return created;
    },
    [refresh]
  );

  const updateCategory = useCallback(
    async (id: number, input: UpdateCategoryInput): Promise<Category> => {
      setActionError(null);
      setBusyId(id);
      try {
        const updated = await defaultCategoriesRepository.update(id, input);
        await refresh();
        return updated;
      } catch (err: unknown) {
        const msg = extractCategoryApiError(err, "Failed to update category");
        setActionError(msg);
        throw err;
      } finally {
        setBusyId(null);
      }
    },
    [refresh]
  );

  const deleteCategory = useCallback(
    async (id: number, reassignTo?: number | null): Promise<void> => {
      setActionError(null);
      setBusyId(id);
      try {
        await defaultCategoriesRepository.remove(id, reassignTo);
        await refresh();
      } finally {
        setBusyId(null);
      }
    },
    [refresh]
  );

  const dismissActionError = useCallback(() => setActionError(null), []);

  return {
    categories,
    groups,
    loading,
    loadError,
    actionError,
    dismissActionError,
    busyId,
    search,
    setSearch,
    kindFilter,
    setKindFilter,
    showArchived,
    setShowArchived,
    refresh,
    createCategory,
    updateCategory,
    deleteCategory,
  };
}
