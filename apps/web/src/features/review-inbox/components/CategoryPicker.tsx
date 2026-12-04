"use client";

import { useId } from "react";
import type { Category } from "../domain/types";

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

  const active = categories.filter((c) => !c.isArchived);
  const spend = active.filter((c) => c.kind === "spend");
  const other = active.filter((c) => c.kind !== "spend");

  return (
    <div className="ri-field">
      <label htmlFor={selectId} className="ri-field-label">
        {label}
      </label>
      <select
        id={selectId}
        className="ri-select"
        value={value ?? ""}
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
  );
}
