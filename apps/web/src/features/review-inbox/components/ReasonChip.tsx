import { reasonLabel } from "../domain/mappers";
import type { InboxReason } from "../domain/types";

const TONE_CLASS: Record<InboxReason, string> = {
  new_vendor: "ri-chip--info",
  no_vendor: "ri-chip--warn",
  first_credit: "ri-chip--accent",
  conflict: "ri-chip--danger",
  unparsed_email: "ri-chip--muted",
};

export interface ReasonChipProps {
  reason: InboxReason | string | null | undefined;
}

export function ReasonChip({ reason }: ReasonChipProps) {
  const tone =
    reason && reason in TONE_CLASS
      ? TONE_CLASS[reason as InboxReason]
      : "ri-chip--muted";

  return <span className={`ri-chip ${tone}`}>{reasonLabel(reason)}</span>;
}
