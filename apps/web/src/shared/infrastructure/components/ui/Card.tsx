import React from "react";

export interface CardProps {
  children: React.ReactNode;
  elevated?: boolean;
  className?: string;
}

export const Card: React.FC<CardProps> = ({
  children,
  elevated = false,
  className = "",
}) => (
  <div className={`nm-card ${elevated ? "nm-card--elevated" : ""} ${className}`.trim()}>
    {children}
  </div>
);
