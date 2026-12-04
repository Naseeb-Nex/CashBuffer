"use client";

import { useId } from "react";

export interface RememberToggleProps {
  id?: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
  isPerson?: boolean;
  disabled?: boolean;
}

export function RememberToggle({
  id,
  checked,
  onChange,
  isPerson = false,
  disabled = false,
}: RememberToggleProps) {
  const generatedId = useId();
  const inputId = id ?? generatedId;
  const hintId = `${inputId}-hint`;

  return (
    <div className="ri-checkbox-wrap">
      <label htmlFor={inputId} className="ri-checkbox-label">
        <input
          id={inputId}
          type="checkbox"
          className="ri-checkbox"
          checked={checked}
          disabled={disabled}
          aria-describedby={isPerson ? hintId : undefined}
          onChange={(e) => onChange(e.target.checked)}
        />
        <span>Remember this vendor</span>
      </label>
      {isPerson && (
        <span id={hintId} className="ri-hint">
          Person transfer: off by default
        </span>
      )}
    </div>
  );
}
