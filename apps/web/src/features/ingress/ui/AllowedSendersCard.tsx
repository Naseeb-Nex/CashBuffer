"use client";

import { useEffect, useState } from "react";
import { AllowedSender, ParserOption } from "../domain/ingress.model";
import { Card, CardHeader, Pill } from "@/shared/infrastructure/components/ui";
import styles from "./AllowedSendersCard.module.css";

const EMAIL_RE = /^[a-z0-9][a-z0-9._%+-]{0,63}@[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$/i;

interface AllowedSendersCardProps {
  items: AllowedSender[];
  parsers: ParserOption[];
  loading: boolean;
  error: string | null;
  onAdd: (senderAddress: string, parserKey: string) => Promise<unknown>;
  onDelete: (id: string) => Promise<void>;
}

export function AllowedSendersCard({
  items,
  parsers,
  loading,
  error,
  onAdd,
  onDelete,
}: AllowedSendersCardProps) {
  const [emailInput, setEmailInput] = useState("");
  const [parserKey, setParserKey] = useState(parsers[0]?.key ?? "");
  const [validationError, setValidationError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [removingId, setRemovingId] = useState<string | null>(null);

  useEffect(() => {
    if (!parserKey && parsers.length > 0) {
      setParserKey(parsers[0].key);
    }
  }, [parsers, parserKey]);

  const activeError = validationError || error;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = emailInput.trim().toLowerCase();
    if (!trimmed || !EMAIL_RE.test(trimmed)) {
      setValidationError("Enter a valid sender email address (e.g. alerts@axis.bank.in).");
      return;
    }
    if (!parserKey) {
      setValidationError("Select a parser for this sender.");
      return;
    }

    setValidationError(null);
    setSubmitting(true);
    try {
      await onAdd(trimmed, parserKey);
      setEmailInput("");
    } catch {
      // Error state is surfaced via `error` prop from useIngress
    } finally {
      setSubmitting(false);
    }
  };

  const handleRemove = async (id: string) => {
    setValidationError(null);
    setRemovingId(id);
    try {
      await onDelete(id);
    } catch {
      // Error state is surfaced via `error` prop from useIngress
    } finally {
      setRemovingId(null);
    }
  };

  return (
    <section className={styles.section} aria-labelledby="card-allowed-senders-heading">
      <Card>
        <CardHeader
          className={styles.header}
          title={<span id="card-allowed-senders-heading">Allowed senders</span>}
          action={
            <Pill>
              <span aria-label={`${items.length} allowed senders`}>
                {items.length} {items.length === 1 ? "sender" : "senders"}
              </span>
            </Pill>
          }
        />

        <p className={styles.subtitle}>
          Only emails from these addresses are fetched and parsed during Gmail checks.
        </p>

        {activeError && (
          <div id="allowed-senders-error" role="alert" className={styles.errorBanner}>
            {activeError}
          </div>
        )}

        {loading ? (
          <div role="status" aria-live="polite" className={styles.emptyState}>
            Loading allowed senders...
          </div>
        ) : items.length === 0 ? (
          <div className={styles.emptyState}>
            No allowed senders configured. Nothing is checked in Gmail until a sender is added.
          </div>
        ) : (
          <ul aria-label="Allowed sender addresses" className={styles.list}>
            {items.map((item) => (
              <li key={item.id} className={styles.row}>
                <div className={styles.rowMeta}>
                  <span className={styles.senderAddress}>{item.senderAddress}</span>
                  <Pill>{item.parserLabel}</Pill>
                </div>
                <button
                  type="button"
                  onClick={() => handleRemove(item.id)}
                  disabled={removingId === item.id || submitting}
                  className={`btn btn-secondary btn-sm ${styles.removeBtn}`}
                  aria-label={`Remove ${item.senderAddress}`}
                >
                  {removingId === item.id ? "Removing..." : "Remove"}
                </button>
              </li>
            ))}
          </ul>
        )}

        <form onSubmit={handleSubmit} noValidate className={styles.form}>
          <div className={`form-group ${styles.emailGroup}`}>
            <label htmlFor="allowed-sender-email" className={`form-label ${styles.label}`}>
              Sender email address
            </label>
            <input
              id="allowed-sender-email"
              type="email"
              inputMode="email"
              placeholder="e.g. alerts@axis.bank.in"
              className={`form-input ${styles.control}`}
              value={emailInput}
              onChange={(e) => {
                setEmailInput(e.target.value);
                if (validationError) setValidationError(null);
              }}
              aria-invalid={Boolean(validationError)}
              aria-describedby={activeError ? "allowed-senders-error" : undefined}
              disabled={submitting}
              required
            />
          </div>

          <div className={`form-group ${styles.parserGroup}`}>
            <label htmlFor="allowed-sender-parser" className={`form-label ${styles.label}`}>
              Parser
            </label>
            <select
              id="allowed-sender-parser"
              className={`form-select ${styles.control}`}
              value={parserKey}
              onChange={(e) => {
                setParserKey(e.target.value);
                if (validationError) setValidationError(null);
              }}
              disabled={submitting || parsers.length === 0}
              aria-label="Select parser"
            >
              {parsers.length === 0 ? (
                <option value="">No parsers available</option>
              ) : (
                parsers.map((p) => (
                  <option key={p.key} value={p.key}>
                    {p.label}
                  </option>
                ))
              )}
            </select>
          </div>

          <button
            type="submit"
            disabled={submitting || parsers.length === 0}
            className={`btn btn-primary btn-sm ${styles.submitBtn}`}
            aria-label="Add allowed sender"
          >
            {submitting ? "Adding..." : "Add sender"}
          </button>
        </form>
      </Card>
    </section>
  );
}
