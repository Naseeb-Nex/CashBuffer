import React from "react";

export interface GlassCardProps {
  children: React.ReactNode;
  className?: string;
}

export const GlassCard: React.FC<GlassCardProps> = ({ children, className = "" }) => (
  <div className={`nm-glass-card ${className}`.trim()}>{children}</div>
);
