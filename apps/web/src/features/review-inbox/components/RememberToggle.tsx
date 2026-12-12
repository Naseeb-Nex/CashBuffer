"use client";

import { useId } from "react";
import styles from "./ReviewInbox.module.css";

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
    <div className={styles.checkboxWrap}>
      <label htmlFor={inputId} className={styles.checkboxLabel}>
        <input
          id={inputId}
          type="checkbox"
          className={styles.checkbox}
          checked={checked}
          disabled={disabled}
          aria-describedby={isPerson ? hintId : undefined}
          onChange={(e) => onChange(e.target.checked)}
        />
        <span>Remember this vendor</span>
      </label>
      {isPerson && (
        <span id={hintId} className={styles.hint}>
          Person transfer: off by default
        </span>
      )}
    </div>
  );
}
