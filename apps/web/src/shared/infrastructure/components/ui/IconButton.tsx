import React from "react";
import Link from "next/link";

export interface IconButtonProps {
  onClick?: () => void;
  href?: string;
  ariaLabel: string;
  size?: "sm" | "md";
  className?: string;
  children?: React.ReactNode;
}

export const IconButton: React.FC<IconButtonProps> = ({
  onClick,
  href,
  ariaLabel,
  size = "md",
  className = "",
  children,
}) => {
  const cls = `nm-icon-btn ${size === "sm" ? "nm-icon-btn--sm" : ""} ${className}`.trim();

  if (href) {
    return (
      <Link href={href} className={cls} aria-label={ariaLabel}>
        {children}
      </Link>
    );
  }

  return (
    <button type="button" onClick={onClick} className={cls} aria-label={ariaLabel}>
      {children}
    </button>
  );
};

export interface IconArrowButtonProps {
  onClick?: () => void;
  href?: string;
  ariaLabel?: string;
  size?: "sm" | "md";
  className?: string;
}

export const IconArrowButton: React.FC<IconArrowButtonProps> = ({
  onClick,
  href,
  ariaLabel = "Open details",
  size = "md",
  className = "",
}) => (
  <IconButton onClick={onClick} href={href} ariaLabel={ariaLabel} size={size} className={className}>
    <svg
      width={size === "sm" ? 13 : 15}
      height={size === "sm" ? 13 : 15}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M7 17L17 7" />
      <path d="M8 7h9v9" />
    </svg>
  </IconButton>
);
