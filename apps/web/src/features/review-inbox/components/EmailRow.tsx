"use client";

import { formatDate } from "@/features/transactions/domain/transaction.service";
import { safeGmailUrl, senderLabel } from "../domain/mappers";
import type { InboxItem } from "../domain/types";
import { ReasonChip } from "./ReasonChip";
import styles from "./ReviewInbox.module.css";

export interface EmailRowProps {
  item: InboxItem;
  onMarkHandled: (id: number) => void;
  busy?: boolean;
}

export function EmailRow({ item, onMarkHandled, busy = false }: EmailRowProps) {
  const gmailUrl = safeGmailUrl(item.emailUrl);
  const sender = senderLabel(item);

  return (
    <article
      className={`nm-card ${styles.row}`}
      aria-label={`Unparsed email from ${sender}`}
    >
      <div className={styles.rowTop}>
        <div className={styles.rowMain}>
          <div className={styles.meta}>
            <span>{formatDate(item.date)}</span>
            <span aria-hidden="true">·</span>
            <span>{sender}</span>
            <ReasonChip reason="unparsed_email" />
          </div>
        </div>

        <div className={styles.controlsActions}>
          {gmailUrl && (
            <a
              href={gmailUrl}
              target="_blank"
              rel="noopener noreferrer"
              className={styles.linkPill}
            >
              Open in Gmail
            </a>
          )}
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => onMarkHandled(item.id)}
            disabled={busy}
          >
            Mark handled
          </button>
        </div>
      </div>
    </article>
  );
}
