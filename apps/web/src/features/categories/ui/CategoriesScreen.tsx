"use client";

import { useState } from "react";
import {
  CATEGORY_KINDS,
  CATEGORY_KIND_LABELS,
  type Category,
  type CategoryKind,
} from "../domain/categories.model";
import { useCategories } from "../infrastructure/hooks/useCategories";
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

  return (
    <div className="cat-page">
      <div className="page-header">
        <div>
          <h1 className="page-title">Categories</h1>
          <p className="page-subtitle">
            Organize household spending, income, transfers, and investments
          </p>
        </div>
        <div className="cat-header-actions">
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => void refresh()}
            disabled={loading}
          >
            {loading ? "Refreshing…" : "Refresh"}
          </button>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => setModal({ type: "add", parent: null })}
          >
            + Add category
          </button>
        </div>
      </div>

      <div className="cat-toolbar card">
        <div className="cat-toolbar-search">
          <label htmlFor="cat-search" className="sr-only">
            Search categories
          </label>
          <input
            id="cat-search"
            type="search"
            className="cat-input"
            placeholder="Search categories or subcategories…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

        <div className="cat-toolbar-filters">
          <label htmlFor="cat-kind-filter" className="cat-filter-label">
            Kind
          </label>
          <select
            id="cat-kind-filter"
            className="cat-select"
            value={kindFilter}
            onChange={(e) =>
              setKindFilter(e.target.value as CategoryKind | "all")
            }
          >
            <option value="all">All kinds</option>
            {CATEGORY_KINDS.map((k) => (
              <option key={k} value={k}>
                {CATEGORY_KIND_LABELS[k]}
              </option>
            ))}
          </select>

          <label className="cat-checkbox-label">
            <input
              type="checkbox"
              className="ri-checkbox"
              checked={showArchived}
              onChange={(e) => setShowArchived(e.target.checked)}
            />
            <span>Show archived</span>
          </label>
        </div>
      </div>

      {loadError && (
        <div className="cat-error-banner" role="alert">
          <span>{loadError}</span>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => void refresh()}
          >
            Retry
          </button>
        </div>
      )}

      {actionError && (
        <div className="cat-error-banner" role="alert">
          <span>{actionError}</span>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={dismissActionError}
          >
            Dismiss
          </button>
        </div>
      )}

      {isInitialLoading ? (
        <div className="card cat-state-card" aria-busy="true">
          <p className="cat-state-title">Loading categories…</p>
          <p className="cat-state-subtitle">
            Fetching household category hierarchy and transaction counts.
          </p>
        </div>
      ) : groups.length === 0 ? (
        <div className="card cat-state-card">
          <p className="cat-state-title">No categories found</p>
          <p className="cat-state-subtitle">
            {search || kindFilter !== "all" || !showArchived
              ? "Try clearing your search, changing the kind filter, or enabling archived categories."
              : "Create your first category to start organizing transactions."}
          </p>
          <div className="cat-state-actions">
            {(search || kindFilter !== "all") && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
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
              className="btn btn-primary btn-sm"
              onClick={() => setModal({ type: "add", parent: null })}
            >
              + Add category
            </button>
          </div>
        </div>
      ) : (
        <div className="cat-groups">
          {groups.map((group) => (
            <section
              key={group.kind}
              className="card cat-group-card"
              aria-labelledby={`cat-group-${group.kind}`}
            >
              <header className="cat-group-header">
                <div className="cat-group-title-wrap">
                  <h2
                    id={`cat-group-${group.kind}`}
                    className="cat-group-title"
                  >
                    {CATEGORY_KIND_LABELS[group.kind]}
                  </h2>
                  <span className="cat-group-count">
                    {group.totalCount}{" "}
                    {group.totalCount === 1 ? "category" : "categories"}
                  </span>
                </div>
              </header>

              <div className="cat-tree-list">
                {group.parents.map((parent) => (
                  <div key={parent.id} className="cat-tree-branch-group">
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
                      onMove={(cat) => setModal({ type: "move", category: cat })}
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
                      <div className="cat-children-list">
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
