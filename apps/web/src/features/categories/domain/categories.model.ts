import type { Category, CategoryKind } from "@/features/review-inbox/domain/types";
import { ApiError } from "@/shared/domain/errors";

export type { Category, CategoryKind };

export const CATEGORY_KINDS: readonly CategoryKind[] = [
  "spend",
  "income",
  "transfer",
  "invest",
] as const;

export const CATEGORY_KIND_LABELS: Record<CategoryKind, string> = {
  spend: "Spend",
  income: "Income",
  transfer: "Transfer",
  invest: "Invest",
};

export interface CategoryNode extends Category {
  children: Category[];
}

export interface CategoryKindGroup {
  kind: CategoryKind;
  parents: CategoryNode[];
  totalCount: number;
}

export interface CategoryTreeFilter {
  search: string;
  kind: CategoryKind | "all";
  showArchived: boolean;
}

function sortByOrderThenName(a: Category, b: Category): number {
  const orderDiff = (a.sortOrder ?? 0) - (b.sortOrder ?? 0);
  if (orderDiff !== 0) return orderDiff;
  return a.name.localeCompare(b.name);
}

export function buildCategoryTree(
  categories: Category[],
  filter: CategoryTreeFilter
): CategoryKindGroup[] {
  const query = filter.search.trim().toLowerCase();
  const visible = categories.filter((c) => filter.showArchived || !c.isArchived);

  const byId = new Map<number, Category>();
  for (const c of visible) {
    byId.set(c.id, c);
  }

  const childrenByParent = new Map<number, Category[]>();
  const topLevel: Category[] = [];

  for (const c of visible) {
    if (c.parentId !== null && byId.has(c.parentId)) {
      const list = childrenByParent.get(c.parentId) ?? [];
      list.push(c);
      childrenByParent.set(c.parentId, list);
    } else {
      // Top-level category, or orphan whose parent is archived/hidden
      topLevel.push(c);
    }
  }

  const kindsToShow =
    filter.kind === "all" ? CATEGORY_KINDS : ([filter.kind] as const);

  const groups: CategoryKindGroup[] = [];

  for (const kind of kindsToShow) {
    const kindParents = topLevel
      .filter((c) => c.kind === kind)
      .sort(sortByOrderThenName);

    const nodes: CategoryNode[] = [];
    let totalCount = 0;

    for (const parent of kindParents) {
      const allChildren = (childrenByParent.get(parent.id) ?? []).sort(
        sortByOrderThenName
      );
      if (!query) {
        nodes.push({ ...parent, children: allChildren });
        totalCount += 1 + allChildren.length;
        continue;
      }

      const parentMatches = parent.name.toLowerCase().includes(query);
      const matchingChildren = allChildren.filter((ch) =>
        ch.name.toLowerCase().includes(query)
      );

      if (parentMatches) {
        nodes.push({ ...parent, children: allChildren });
        totalCount += 1 + allChildren.length;
      } else if (matchingChildren.length > 0) {
        nodes.push({ ...parent, children: matchingChildren });
        totalCount += 1 + matchingChildren.length;
      }
    }

    if (nodes.length > 0) {
      groups.push({ kind, parents: nodes, totalCount });
    }
  }

  return groups;
}

export function formatCategoryOptionLabel(
  cat: Category,
  allCategories: Category[]
): string {
  if (cat.parentId !== null) {
    const parent = allCategories.find((p) => p.id === cat.parentId);
    if (parent) return `${parent.name} > ${cat.name}`;
  }
  return cat.name;
}

export function extractCategoryApiError(err: unknown, fallback: string): string {
  if (err instanceof ApiError) {
    if (err.statusCode === 409) {
      return err.message || "Conflict: category name already exists or is in use.";
    }
    if (err.statusCode === 400 || err.statusCode === 422) {
      return err.message || fallback;
    }
    return err.message || fallback;
  }
  if (err instanceof Error && err.message) {
    return err.message;
  }
  return fallback;
}
