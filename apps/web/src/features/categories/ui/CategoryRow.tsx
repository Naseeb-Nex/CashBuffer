"use client";

import { useState, type KeyboardEvent } from "react";
import {
  CATEGORY_KINDS,
  CATEGORY_KIND_LABELS,
  type Category,
  type CategoryKind,
} from "../domain/categories.model";

interface CategoryRowProps {
  category: Category;
  isChild: boolean;
  hasChildren: boolean;
  busy: boolean;
  onAddSubcategory?: (parent: Category) => void;
  onRename: (id: number, name: string) => Promise<void>;
  onChangeKind: (id: number, kind: CategoryKind) => Promise<void>;
  onMove: (category: Category) => void;
  onToggleArchive: (category: Category) => Promise<void>;
  onDelete: (category: Category) => void;
}

export function CategoryRow({
  category,
  isChild,
  hasChildren,
  busy,
  onAddSubcategory,
  onRename,
  onChangeKind,
  onMove,
  onToggleArchive,
  onDelete,
}: CategoryRowProps) {
  const [editing, setEditing] = useState(false);
  const [draftName, setDraftName] = useState(category.name);
  const [savingRename, setSavingRename] = useState(false);

  const startRename = () => {
    setDraftName(category.name);
    setEditing(true);
  };

  const cancelRename = () => {
    setDraftName(category.name);
    setEditing(false);
  };

  const submitRename = async () => {
    const trimmed = draftName.trim();
    if (!trimmed || trimmed === category.name) {
      cancelRename();
      return;
    }
    setSavingRename(true);
    try {
      await onRename(category.id, trimmed);
      setEditing(false);
    } catch {
      // Error surfaced via hook actionError banner; keep editing open
    } finally {
      setSavingRename(false);
    }
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter") {
      e.preventDefault();
      void submitRename();
    } else if (e.key === "Escape") {
      e.preventDefault();
      cancelRename();
    }
  };

  const kindDisabledReason = hasChildren
    ? "Cannot change kind while category has subcategories"
    : undefined;

  return (
    <div
      className={`cat-row ${isChild ? "cat-row--child" : "cat-row--parent"} ${
        category.isArchived ? "cat-row--archived" : ""
      }`}
      data-category-id={category.id}
    >
      <div className="cat-row-main">
        {isChild && (
          <span className="cat-tree-branch" aria-hidden="true">
            ↳
          </span>
        )}

        {editing ? (
          <div className="cat-inline-rename">
            <input
              type="text"
              className="cat-input cat-input--sm"
              value={draftName}
              onChange={(e) => setDraftName(e.target.value)}
              onKeyDown={handleKeyDown}
              aria-label={`Rename ${category.name}`}
              autoFocus
              disabled={savingRename}
            />
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => void submitRename()}
              disabled={savingRename || !draftName.trim()}
            >
              {savingRename ? "Saving…" : "Save"}
            </button>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={cancelRename}
              disabled={savingRename}
            >
              Cancel
            </button>
          </div>
        ) : (
          <div className="cat-row-identity">
            <span className="cat-row-name">{category.name}</span>
            <span className={`cat-kind-badge cat-kind-badge--${category.kind}`}>
              {CATEGORY_KIND_LABELS[category.kind]}
            </span>
            <span className="cat-tx-pill" title={`${category.txCount} transactions`}>
              {category.txCount} tx
            </span>
            {category.isArchived && (
              <span className="badge badge-dark">Archived</span>
            )}
          </div>
        )}
      </div>

      <div className="cat-row-actions">
        {!isChild && onAddSubcategory && !category.isArchived && (
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => onAddSubcategory(category)}
            disabled={busy}
          >
            + Subcategory
          </button>
        )}

        {!editing && (
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={startRename}
            disabled={busy}
          >
            Rename
          </button>
        )}

        <select
          className="cat-select cat-select--sm"
          value={category.kind}
          disabled={busy || hasChildren}
          title={kindDisabledReason ?? "Change category kind"}
          aria-label={`Kind for ${category.name}`}
          onChange={(e) =>
            void onChangeKind(category.id, e.target.value as CategoryKind)
          }
        >
          {CATEGORY_KINDS.map((k) => (
            <option key={k} value={k}>
              {CATEGORY_KIND_LABELS[k]}
            </option>
          ))}
        </select>

        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={() => onMove(category)}
          disabled={busy || hasChildren}
          title={
            hasChildren
              ? "Category with subcategories cannot be moved under another parent"
              : isChild
              ? "Move to another parent or make top-level"
              : "Move under a parent category"
          }
        >
          {isChild ? "Move / Top-level" : "Move"}
        </button>

        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={() => void onToggleArchive(category)}
          disabled={busy}
        >
          {category.isArchived ? "Restore" : "Archive"}
        </button>

        <button
          type="button"
          className="btn btn-danger btn-sm"
          onClick={() => onDelete(category)}
          disabled={busy || hasChildren}
          title={
            hasChildren
              ? "Delete or move subcategories first"
              : "Delete category"
          }
        >
          Delete
        </button>
      </div>
    </div>
  );
}
