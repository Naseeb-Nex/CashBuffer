"use client";

import { useState, type FormEvent } from "react";
import { ApiError } from "@/shared/domain/errors";
import {
  CATEGORY_KINDS,
  CATEGORY_KIND_LABELS,
  type Category,
  type CategoryKind,
  extractCategoryApiError,
  formatCategoryOptionLabel,
} from "../domain/categories.model";

interface AddCategoryModalProps {
  parent: Category | null;
  onClose: () => void;
  onCreate: (input: {
    name: string;
    kind: CategoryKind;
    parentId?: number | null;
  }) => Promise<Category>;
}

export function AddCategoryModal({
  parent,
  onClose,
  onCreate,
}: AddCategoryModalProps) {
  const [name, setName] = useState("");
  const [kind, setKind] = useState<CategoryKind>(parent ? parent.kind : "spend");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) {
      setError("Name is required");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await onCreate({
        name: trimmed,
        kind: parent ? parent.kind : kind,
        parentId: parent ? parent.id : null,
      });
      onClose();
    } catch (err: unknown) {
      setError(extractCategoryApiError(err, "Failed to create category"));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="add-category-title"
    >
      <div className="modal-dialog">
        <h2 id="add-category-title" className="modal-title">
          {parent ? `Add subcategory under ${parent.name}` : "Add category"}
        </h2>

        <form onSubmit={(e) => void handleSubmit(e)} className="cat-modal-form">
          {error && (
            <div className="cat-error-banner" role="alert">
              {error}
            </div>
          )}

          <div className="cat-field">
            <label htmlFor="cat-add-name" className="cat-field-label">
              Name
            </label>
            <input
              id="cat-add-name"
              type="text"
              className="cat-input"
              placeholder={parent ? "e.g., Coffee shops" : "e.g., Dining"}
              value={name}
              onChange={(e) => setName(e.target.value)}
              autoFocus
              disabled={submitting}
            />
          </div>

          <div className="cat-field">
            <label htmlFor="cat-add-kind" className="cat-field-label">
              Kind
            </label>
            <select
              id="cat-add-kind"
              className="cat-select"
              value={parent ? parent.kind : kind}
              onChange={(e) => setKind(e.target.value as CategoryKind)}
              disabled={submitting || parent !== null}
            >
              {CATEGORY_KINDS.map((k) => (
                <option key={k} value={k}>
                  {CATEGORY_KIND_LABELS[k]}
                </option>
              ))}
            </select>
            {parent && (
              <span className="cat-field-hint">
                Subcategories inherit their parent&apos;s kind (
                {CATEGORY_KIND_LABELS[parent.kind]}).
              </span>
            )}
          </div>

          <div className="modal-actions">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={onClose}
              disabled={submitting}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="btn btn-primary btn-sm"
              disabled={submitting || !name.trim()}
            >
              {submitting ? "Creating…" : parent ? "Add subcategory" : "Create"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

interface MoveCategoryModalProps {
  category: Category;
  allCategories: Category[];
  onClose: () => void;
  onMove: (id: number, parentId: number | null) => Promise<void>;
}

export function MoveCategoryModal({
  category,
  allCategories,
  onClose,
  onMove,
}: MoveCategoryModalProps) {
  const [targetParentId, setTargetParentId] = useState<string>(
    category.parentId !== null ? String(category.parentId) : ""
  );
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const eligibleParents = allCategories.filter(
    (c) =>
      c.id !== category.id &&
      c.parentId === null &&
      c.kind === category.kind &&
      !c.isArchived
  );

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const nextParentId = targetParentId === "" ? null : Number(targetParentId);
    if (nextParentId === category.parentId) {
      onClose();
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await onMove(category.id, nextParentId);
      onClose();
    } catch (err: unknown) {
      setError(extractCategoryApiError(err, "Failed to move category"));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="move-category-title"
    >
      <div className="modal-dialog">
        <h2 id="move-category-title" className="modal-title">
          Move &ldquo;{category.name}&rdquo;
        </h2>

        <form onSubmit={(e) => void handleSubmit(e)} className="cat-modal-form">
          {error && (
            <div className="cat-error-banner" role="alert">
              {error}
            </div>
          )}

          <div className="cat-field">
            <label htmlFor="cat-move-parent" className="cat-field-label">
              Parent category ({CATEGORY_KIND_LABELS[category.kind]})
            </label>
            <select
              id="cat-move-parent"
              className="cat-select"
              value={targetParentId}
              onChange={(e) => setTargetParentId(e.target.value)}
              disabled={submitting}
            >
              <option value="">Top-level (no parent)</option>
              {eligibleParents.map((p) => (
                <option key={p.id} value={String(p.id)}>
                  {p.name}
                </option>
              ))}
            </select>
            <span className="cat-field-hint">
              Only top-level {CATEGORY_KIND_LABELS[category.kind].toLowerCase()}{" "}
              categories can be parents (two levels max).
            </span>
          </div>

          <div className="modal-actions">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={onClose}
              disabled={submitting}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="btn btn-primary btn-sm"
              disabled={submitting}
            >
              {submitting ? "Moving…" : "Save location"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

interface DeleteCategoryModalProps {
  category: Category;
  allCategories: Category[];
  onClose: () => void;
  onConfirmDelete: (id: number, reassignTo?: number | null) => Promise<void>;
}

export function DeleteCategoryModal({
  category,
  allCategories,
  onClose,
  onConfirmDelete,
}: DeleteCategoryModalProps) {
  const candidates = allCategories.filter(
    (c) => c.id !== category.id && !c.isArchived
  );

  const [requiresReassign, setRequiresReassign] = useState<boolean>(
    category.txCount > 0
  );
  const [reassignTo, setReassignTo] = useState<string>(
    candidates[0] ? String(candidates[0].id) : ""
  );
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (requiresReassign && !reassignTo) {
      setError("Please select a category to reassign transactions and rules to.");
      return;
    }

    setSubmitting(true);
    setError(null);
    try {
      await onConfirmDelete(
        category.id,
        requiresReassign ? Number(reassignTo) : undefined
      );
      onClose();
    } catch (err: unknown) {
      if (err instanceof ApiError && err.statusCode === 409 && !requiresReassign) {
        // Category has vendor_rules pointing to it even if txCount === 0
        setRequiresReassign(true);
        setError(
          "This category is referenced by rules or transactions. Choose a replacement category below."
        );
      } else {
        setError(extractCategoryApiError(err, "Failed to delete category"));
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="delete-category-title"
    >
      <div className="modal-dialog">
        <h2 id="delete-category-title" className="modal-title">
          Delete &ldquo;{category.name}&rdquo;
        </h2>

        <form onSubmit={(e) => void handleSubmit(e)} className="cat-modal-form">
          {error && (
            <div className="cat-error-banner" role="alert">
              {error}
            </div>
          )}

          {requiresReassign ? (
            <>
              <p className="modal-body">
                {category.txCount > 0
                  ? `This category has ${category.txCount} transaction${
                      category.txCount === 1 ? "" : "s"
                    }. Reassign them (and any matching rules) before deleting:`
                  : "Reassign existing rules and transactions to another category before deleting:"}
              </p>

              <div className="cat-field">
                <label htmlFor="cat-reassign-to" className="cat-field-label">
                  Reassign to
                </label>
                <select
                  id="cat-reassign-to"
                  className="cat-select"
                  value={reassignTo}
                  onChange={(e) => setReassignTo(e.target.value)}
                  disabled={submitting || candidates.length === 0}
                >
                  {candidates.length === 0 ? (
                    <option value="">No active categories available</option>
                  ) : (
                    candidates.map((c) => (
                      <option key={c.id} value={String(c.id)}>
                        {formatCategoryOptionLabel(c, allCategories)} (
                        {CATEGORY_KIND_LABELS[c.kind]})
                      </option>
                    ))
                  )}
                </select>
              </div>
            </>
          ) : (
            <p className="modal-body">
              Are you sure you want to permanently delete{" "}
              <strong>{category.name}</strong>? This action cannot be undone.
            </p>
          )}

          <div className="modal-actions">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={onClose}
              disabled={submitting}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="btn btn-danger btn-sm"
              disabled={submitting || (requiresReassign && !reassignTo)}
            >
              {submitting
                ? "Deleting…"
                : requiresReassign
                ? "Reassign & Delete"
                : "Delete"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
