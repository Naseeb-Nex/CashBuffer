import React from "react";

export interface PillProps {
  children: React.ReactNode;
  trend?: "up" | "down" | "neutral";
  tone?: "dark" | "light";
  className?: string;
}

export const Pill: React.FC<PillProps> = ({
  children,
  trend = "neutral",
  tone = "dark",
  className = "",
}) => {
  const trendCls = trend === "up" ? "nm-pill--up" : trend === "down" ? "nm-pill--down" : "";
  const toneCls = tone === "light" ? "nm-pill--light" : "";

  return (
    <span className={`nm-pill ${trendCls} ${toneCls} ${className}`.trim()}>
      {trend === "up" && <span aria-hidden="true">▲</span>}
      {trend === "down" && <span aria-hidden="true">▼</span>}
      {children}
    </span>
  );
};

export const Chip = Pill;
export type ChipProps = PillProps;
