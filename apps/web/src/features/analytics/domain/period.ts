import { PeriodKey } from "./analytics.model";

export function resolvePeriod(
  key: PeriodKey,
  today: Date,
  custom?: { from: string; to: string }
): { from: string; to: string } {
  if (key === "custom" && custom) return custom;

  const y = today.getFullYear();
  const m = today.getMonth();
  const d = today.getDate();

  const to = formatDate(today);

  switch (key) {
    case "this-month":
      return { from: formatDate(new Date(y, m, 1)), to };
    case "last-month": {
      const start = new Date(y, m - 1, 1);
      const end = new Date(y, m, 0);
      return { from: formatDate(start), to: formatDate(end) };
    }
    case "last-3m":
      return { from: formatDate(new Date(y, m - 2, 1)), to };
    case "last-6m":
      return { from: formatDate(new Date(y, m - 5, 1)), to };
    case "ytd":
      return { from: `${y}-01-01`, to };
    default:
      return { from: formatDate(today), to };
  }
}

function formatDate(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function formatPeriodLabel(key: PeriodKey): string {
  switch (key) {
    case "this-month": return "This Month";
    case "last-month": return "Last Month";
    case "last-3m": return "Last 3 Months";
    case "last-6m": return "Last 6 Months";
    case "ytd": return "Year to Date";
    case "custom": return "Custom";
  }
}
