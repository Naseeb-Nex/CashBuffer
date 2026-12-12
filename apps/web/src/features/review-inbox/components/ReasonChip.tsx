import { Chip } from "@/shared/infrastructure/components/ui";
import { reasonLabel } from "../domain/mappers";
import type { InboxReason } from "../domain/types";
import styles from "./ReviewInbox.module.css";

const TONE_CLASS: Record<InboxReason, string> = {
  new_vendor: styles.chipInfo,
  no_vendor: styles.chipWarn,
  first_credit: styles.chipAccent,
  conflict: styles.chipDanger,
  unparsed_email: styles.chipMuted,
};

export interface ReasonChipProps {
  reason: InboxReason | string | null | undefined;
}

export function ReasonChip({ reason }: ReasonChipProps) {
  const tone =
    reason && reason in TONE_CLASS
      ? TONE_CLASS[reason as InboxReason]
      : styles.chipMuted;

  return <Chip className={tone}>{reasonLabel(reason)}</Chip>;
}
