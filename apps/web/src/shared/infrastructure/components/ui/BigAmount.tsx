import React from "react";

export interface BigAmountProps {
  value: number | string;
  currency?: string;
  size?: "sm" | "md" | "lg";
  showSign?: boolean;
  className?: string;
}

export const BigAmount: React.FC<BigAmountProps> = ({
  value,
  currency = "$",
  size = "md",
  showSign = false,
  className = "",
}) => {
  const num = typeof value === "number" ? value : Number.parseFloat(String(value).replace(/[^0-9.-]/g, ""));
  const isNegative = Number.isFinite(num) && num < 0;
  const abs = Number.isFinite(num) ? Math.abs(num) : 0;
  const [intPart, decPart] = abs.toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).split(".");

  const sign = isNegative ? "-" : showSign && abs > 0 ? "+" : "";
  const sizeCls = size === "lg" ? "nm-big-amount--lg" : size === "sm" ? "nm-big-amount--sm" : "";

  return (
    <span className={`nm-big-amount ${sizeCls} ${className}`.trim()}>
      {sign}
      {currency}
      {intPart}
      <small className="nm-big-amount-dec">.{decPart}</small>
    </span>
  );
};
