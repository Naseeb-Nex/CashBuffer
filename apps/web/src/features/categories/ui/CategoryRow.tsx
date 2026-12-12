"use client";

import { useState, type KeyboardEvent } from "react";
import { Pill } from "@/shared/infrastructure/components/ui";
import {
  CATEGORY_KINDS,
  CATEGORY_KIND_LABELS,
  type Category,
  type CategoryKind,
} from "../domain/categories.model";
import styles from "./Categories.module.css";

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

const KIND_CLASS: Record<CategoryKind, string> = {
  spend: styles.kindSpend,
  income: styles.kindIncome,
  transfer: styles.kindTransfer,
  invest: styles.kindInvest,
};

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
      className={`${styles.row} ${
        category.isArchived ? styles.rowArchived : ""
      }`}
      data-category-id={category.id}
    >
      <div className={styles.rowMain}>
        {isChild && (
          <span className={styles.treeBranch} aria-hidden="true">
            ↳
          </span>
        )}

        {editing ? (
          <div className={styles.inlineRename}>
            <input
              type="text"
              className={`${styles.input} ${styles.inputSm}`}
              value={draftName}
              onChange={(e) => setDraftName(e.target.value)}
              onKeyDown={handleKeyDown}
              aria-label={`Rename ${category.name}`}
              autoFocus
              disabled={savingRename}
            />
            <button
              type="button"
              className={`${styles.btnPrimary} ${styles.btnCompact}`}
              onClick={() => void submitRename()}
              disabled={savingRename || !draftName.trim()}
            >
              {savingRename ? "Saving…" : "Save"}
            </button>
            <button
              type="button"
              className={`${styles.btnSecondary} ${styles.btnCompact}`}
              onClick={cancelRename}
              disabled={savingRename}
            >
              Cancel
            </button>
          </div>
        ) : (
          <div className={styles.rowIdentity}>
            <span
              className={`${styles.rowName} ${
                !isChild ? styles.rowParentName : ""
              }`}
            >
              {category.name}
            </span>
            <span className={`${styles.kindPill} ${KIND_CLASS[category.kind]}`}>
              {CATEGORY_KIND_LABELS[category.kind]}
            </span>
            <span title={`${category.txCount} transactions`}>
              <Pill>{category.txCount} tx</Pill>
            </span>
            {category.isArchived && <Pill>Archived</Pill>}
          </div>
        )}
      </div>

      <div className={styles.rowActions}>
        {!isChild && onAddSubcategory && !category.isArchived && (
          <button
            type="button"
            className={`${styles.btnSecondary} ${styles.btnCompact}`}
            onClick={() => onAddSubcategory(category)}
            disabled={busy}
          >
            + Subcategory
          </button>
        )}

        {!editing && (
          <button
            type="button"
            className={`${styles.btnSecondary} ${styles.btnCompact}`}
            onClick={startRename}
            disabled={busy}
          >
            Rename
          </button>
        )}

        <select
          className={`${styles.select} ${styles.selectSm}`}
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
          className={`${styles.btnSecondary} ${styles.btnCompact}`}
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
          className={`${styles.btnSecondary} ${styles.btnCompact}`}
          onClick={() => void onToggleArchive(category)}
          disabled={busy}
        >
          {category.isArchived ? "Restore" : "Archive"}
        </button>

        <button
          type="button"
          className={styles.btnDanger}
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
