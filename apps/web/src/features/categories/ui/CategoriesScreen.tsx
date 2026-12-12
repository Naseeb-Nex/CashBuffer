"use client";

import { useState } from "react";
import {
  Card,
  CardHeader,
  GlassCard,
  Pill,
  Segmented,
} from "@/shared/infrastructure/components/ui";
import {
  CATEGORY_KINDS,
  CATEGORY_KIND_LABELS,
  type Category,
  type CategoryKind,
} from "../domain/categories.model";
import { useCategories } from "../infrastructure/hooks/useCategories";
import styles from "./Categories.module.css";
import {
  AddCategoryModal,
  DeleteCategoryModal,
  MoveCategoryModal,
} from "./CategoryModals";
import { CategoryRow } from "./CategoryRow";

type ModalState =
  | { type: "none" }
  | { type: "add"; parent: Category | null }
  | { type: "move"; category: Category }
  | { type: "delete"; category: Category };

const KIND_FILTER_OPTIONS = [
  { value: "all", label: "All kinds" },
  ...CATEGORY_KINDS.map((k) => ({
    value: k,
    label: CATEGORY_KIND_LABELS[k],
  })),
];

export function CategoriesScreen() {
  const {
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
  } = useCategories();

  const [modal, setModal] = useState<ModalState>({ type: "none" });

  const isInitialLoading = loading && categories.length === 0;
  const activeCount = categories.filter((c) => !c.isArchived).length;
  const archivedCount = categories.length - activeCount;
  const topLevelCount = categories.filter(
    (c) => !c.isArchived && c.parentId === null
  ).length;
  const subcategoryCount = activeCount - topLevelCount;
  const totalTxCount = categories.reduce((sum, c) => sum + (c.txCount ?? 0), 0);

  return (
    <div className={styles.page}>
      <div className={styles.header}>
        <div className={styles.headerText}>
          <h1 className={styles.title}>Categories</h1>
          <p className={styles.subtitle}>
            Organize household spending, income, transfers, and investments
          </p>
        </div>
        <div className={styles.headerActions}>
          <button
            type="button"
            className={styles.btnSecondary}
            onClick={() => void refresh()}
            disabled={loading}
          >
            {loading ? "Refreshing…" : "Refresh"}
          </button>
          <button
            type="button"
            className={styles.btnPrimary}
            onClick={() => setModal({ type: "add", parent: null })}
          >
            + Add category
          </button>
        </div>
      </div>

      <div className={styles.summaryGrid}>
        <GlassCard className={styles.heroCard}>
          <div className={styles.heroGlow}>
            <CardHeader
              title="Active categories"
              action={<Pill tone="light">{totalTxCount} tx</Pill>}
            />
            <div className={styles.heroMetricRow}>
              <span className={styles.heroNumber}>{activeCount}</span>
              <span className={styles.heroUnit}>
                of {categories.length} total
              </span>
            </div>
          </div>
        </GlassCard>

        <Card className={styles.statCard}>
          <CardHeader title="Structure" />
          <div>
            <div className={styles.statValue}>{topLevelCount}</div>
            <div className={styles.statSub}>
              Top-level · {subcategoryCount}{" "}
              {subcategoryCount === 1 ? "subcategory" : "subcategories"}
            </div>
          </div>
        </Card>

        <Card className={styles.statCard}>
          <CardHeader title="Archived" />
          <div>
            <div className={styles.statValue}>{archivedCount}</div>
            <div className={styles.statSub}>
              {showArchived ? "Shown in list" : "Hidden from list"}
            </div>
          </div>
        </Card>
      </div>

      <Card className={styles.toolbarCard}>
        <div className={styles.toolbar}>
          <div className={styles.searchWrap}>
            <label htmlFor="cat-search" className="sr-only">
              Search categories
            </label>
            <svg
              className={styles.searchIcon}
              width="15"
              height="15"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <circle cx="11" cy="11" r="8" />
              <path d="m21 21-4.3-4.3" />
            </svg>
            <input
              id="cat-search"
              type="search"
              className={`${styles.input} ${styles.searchInput}`}
              placeholder="Search categories or subcategories…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <div className={styles.toolbarFilters}>
            <div className={styles.segmentedWrap}>
              <Segmented
                options={KIND_FILTER_OPTIONS}
                value={kindFilter}
                onChange={(val) => setKindFilter(val as CategoryKind | "all")}
                ariaLabel="Kind"
              />
            </div>

            <label className={styles.checkboxPill}>
              <input
                type="checkbox"
                className={styles.checkboxInput}
                checked={showArchived}
                onChange={(e) => setShowArchived(e.target.checked)}
              />
              <span>Show archived</span>
            </label>
          </div>
        </div>
      </Card>

      {loadError && (
        <div className={styles.errorBanner} role="alert">
          <span>{loadError}</span>
          <button
            type="button"
            className={`${styles.btnSecondary} ${styles.btnCompact}`}
            onClick={() => void refresh()}
          >
            Retry
          </button>
        </div>
      )}

      {actionError && (
        <div className={styles.errorBanner} role="alert">
          <span>{actionError}</span>
          <button
            type="button"
            className={`${styles.btnSecondary} ${styles.btnCompact}`}
            onClick={dismissActionError}
          >
            Dismiss
          </button>
        </div>
      )}

      {isInitialLoading ? (
        <Card className={styles.stateCard}>
          <div aria-busy="true">
            <p className={styles.stateTitle}>Loading categories…</p>
            <p className={styles.stateSubtitle}>
              Fetching household category hierarchy and transaction counts.
            </p>
          </div>
        </Card>
      ) : groups.length === 0 ? (
        <Card className={styles.stateCard}>
          <p className={styles.stateTitle}>No categories found</p>
          <p className={styles.stateSubtitle}>
            {search || kindFilter !== "all" || !showArchived
              ? "Try clearing your search, changing the kind filter, or enabling archived categories."
              : "Create your first category to start organizing transactions."}
          </p>
          <div className={styles.stateActions}>
            {(search || kindFilter !== "all") && (
              <button
                type="button"
                className={styles.btnSecondary}
                onClick={() => {
                  setSearch("");
                  setKindFilter("all");
                }}
              >
                Clear filters
              </button>
            )}
            <button
              type="button"
              className={styles.btnPrimary}
              onClick={() => setModal({ type: "add", parent: null })}
            >
              + Add category
            </button>
          </div>
        </Card>
      ) : (
        <div className={styles.groups}>
          {groups.map((group) => (
            <section
              key={group.kind}
              aria-labelledby={`cat-group-${group.kind}`}
            >
              <Card className={styles.groupCard}>
                <CardHeader
                  title={
                    <span id={`cat-group-${group.kind}`}>
                      {CATEGORY_KIND_LABELS[group.kind]}
                    </span>
                  }
                  action={
                    <Pill>
                      {group.totalCount}{" "}
                      {group.totalCount === 1 ? "category" : "categories"}
                    </Pill>
                  }
                />

                <div className={styles.treeList}>
                  {group.parents.map((parent) => (
                    <div key={parent.id} className={styles.branchGroup}>
                      <CategoryRow
                        category={parent}
                        isChild={false}
                        hasChildren={parent.children.length > 0}
                        busy={busyId === parent.id}
                        onAddSubcategory={(p) =>
                          setModal({ type: "add", parent: p })
                        }
                        onRename={async (id, name) => {
                          await updateCategory(id, { name });
                        }}
                        onChangeKind={async (id, kind) => {
                          await updateCategory(id, { kind });
                        }}
                        onMove={(cat) =>
                          setModal({ type: "move", category: cat })
                        }
                        onToggleArchive={async (cat) => {
                          await updateCategory(cat.id, {
                            isArchived: !cat.isArchived,
                          });
                        }}
                        onDelete={(cat) =>
                          setModal({ type: "delete", category: cat })
                        }
                      />

                      {parent.children.length > 0 && (
                        <div className={styles.childrenList}>
                          {parent.children.map((child) => (
                            <CategoryRow
                              key={child.id}
                              category={child}
                              isChild={true}
                              hasChildren={false}
                              busy={busyId === child.id}
                              onRename={async (id, name) => {
                                await updateCategory(id, { name });
                              }}
                              onChangeKind={async (id, kind) => {
                                await updateCategory(id, { kind });
                              }}
                              onMove={(cat) =>
                                setModal({ type: "move", category: cat })
                              }
                              onToggleArchive={async (cat) => {
                                await updateCategory(cat.id, {
                                  isArchived: !cat.isArchived,
                                });
                              }}
                              onDelete={(cat) =>
                                setModal({ type: "delete", category: cat })
                              }
                            />
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </Card>
            </section>
          ))}
        </div>
      )}

      {modal.type === "add" && (
        <AddCategoryModal
          parent={modal.parent}
          onClose={() => setModal({ type: "none" })}
          onCreate={createCategory}
        />
      )}

      {modal.type === "move" && (
        <MoveCategoryModal
          category={modal.category}
          allCategories={categories}
          onClose={() => setModal({ type: "none" })}
          onMove={async (id, parentId) => {
            await updateCategory(id, { parentId });
          }}
        />
      )}

      {modal.type === "delete" && (
        <DeleteCategoryModal
          category={modal.category}
          allCategories={categories}
          onClose={() => setModal({ type: "none" })}
          onConfirmDelete={deleteCategory}
        />
      )}
    </div>
  );
}
