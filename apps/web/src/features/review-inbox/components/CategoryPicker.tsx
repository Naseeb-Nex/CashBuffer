"use client";

import { useId } from "react";
import type { Category } from "../domain/types";
import styles from "./ReviewInbox.module.css";

export interface CategoryPickerProps {
  id?: string;
  categories: Category[];
  value: number | "" | null | undefined;
  onChange: (categoryId: number) => void;
  disabled?: boolean;
  label?: string;
}

export function CategoryPicker({
  id,
  categories,
  value,
  onChange,
  disabled = false,
  label = "Category",
}: CategoryPickerProps) {
  const generatedId = useId();
  const selectId = id ?? generatedId;
  const subSelectId = `${selectId}-sub`;

  const active = categories.filter((c) => !c.isArchived);
  const parents = active.filter((c) => c.parentId === null);
  const spend = parents.filter((c) => c.kind === "spend");
  const other = parents.filter((c) => c.kind !== "spend");

  const numericValue =
    value !== "" && value !== null && value !== undefined ? Number(value) : null;
  const selectedCat =
    numericValue !== null ? active.find((c) => c.id === numericValue) ?? null : null;

  const selectedParentId: number | "" = selectedCat
    ? selectedCat.parentId !== null
      ? selectedCat.parentId
      : selectedCat.id
    : "";
  const selectedSubId: number | "" =
    selectedCat && selectedCat.parentId !== null ? selectedCat.id : "";

  const selectedParent =
    selectedParentId !== ""
      ? parents.find((p) => p.id === selectedParentId) ?? null
      : null;
  const subcategories =
    selectedParentId !== ""
      ? active.filter((c) => c.parentId === selectedParentId)
      : [];

  return (
    <>
      <div className={styles.field}>
        <label htmlFor={selectId} className={styles.fieldLabel}>
          {label}
        </label>
        <select
          id={selectId}
          className={styles.select}
          value={selectedParentId}
          disabled={disabled}
          onChange={(e) => {
            const next = Number(e.target.value);
            if (!Number.isNaN(next) && e.target.value !== "") {
              onChange(next);
            }
          }}
        >
          <option value="">Select category…</option>
          {spend.length > 0 && (
            <optgroup label="Spend">
              {spend.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {cat.name}
                </option>
              ))}
            </optgroup>
          )}
          {other.length > 0 && (
            <optgroup label="Other">
              {other.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {cat.name}
                </option>
              ))}
            </optgroup>
          )}
        </select>
      </div>

      {subcategories.length > 0 && (
        <div className={styles.field}>
          <label htmlFor={subSelectId} className={styles.fieldLabel}>
            Subcategory
          </label>
          <select
            id={subSelectId}
            className={styles.select}
            value={selectedSubId}
            disabled={disabled}
            onChange={(e) => {
              const raw = e.target.value;
              if (raw === "") {
                if (selectedParentId !== "") {
                  onChange(Number(selectedParentId));
                }
                return;
              }
              const next = Number(raw);
              if (!Number.isNaN(next)) {
                onChange(next);
              }
            }}
          >
            <option value="">
              {selectedParent ? `${selectedParent.name} (general)` : "Optional subcategory…"}
            </option>
            {subcategories.map((sub) => (
              <option key={sub.id} value={sub.id}>
                {sub.name}
              </option>
            ))}
          </select>
        </div>
      )}
    </>
  );
}
