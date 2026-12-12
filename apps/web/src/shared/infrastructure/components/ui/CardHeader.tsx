import React from "react";
import { IconArrowButton } from "./IconButton.tsx";

export interface CardHeaderProps {
  title: React.ReactNode;
  action?: React.ReactNode;
  onActionClick?: () => void;
  actionHref?: string;
  actionAriaLabel?: string;
  showArrow?: boolean;
  className?: string;
}

export const CardHeader: React.FC<CardHeaderProps> = ({
  title,
  action,
  onActionClick,
  actionHref,
  actionAriaLabel,
  showArrow,
  className = "",
}) => {
  const shouldShowArrow = showArrow ?? Boolean(onActionClick || actionHref);

  return (
    <div className={`nm-card-header ${className}`.trim()}>
      <h3 className="nm-card-title">{title}</h3>
      {(action || shouldShowArrow) && (
        <div className="nm-card-header-right">
          {action}
          {shouldShowArrow && (
            <IconArrowButton
              onClick={onActionClick}
              href={actionHref}
              ariaLabel={actionAriaLabel}
            />
          )}
        </div>
      )}
    </div>
  );
};
