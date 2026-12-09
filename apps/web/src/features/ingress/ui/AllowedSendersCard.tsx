"use client";

import { useEffect, useState } from "react";
import { AllowedSender, ParserOption } from "../domain/ingress.model";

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
    <div
      className="card"
      style={{ marginBottom: "var(--space-lg)" }}
      aria-labelledby="card-allowed-senders-heading"
    >
      <div className="settings-card-header" style={{ marginBottom: "var(--space-sm)" }}>
        <div>
          <h3 id="card-allowed-senders-heading" className="card-title">
            Allowed senders
          </h3>
          <p
            style={{
              margin: "var(--space-2xs) 0 0",
              fontSize: "var(--font-caption-size)",
              color: "var(--ink-muted)",
            }}
          >
            Only emails from these addresses are fetched and parsed during Gmail checks.
          </p>
        </div>
        <span
          className="badge badge-neutral"
          style={{ whiteSpace: "nowrap", flexShrink: 0 }}
          aria-label={`${items.length} allowed senders`}
        >
          {items.length} {items.length === 1 ? "sender" : "senders"}
        </span>
      </div>

      {activeError && (
        <div
          id="allowed-senders-error"
          role="alert"
          style={{
            marginBottom: "var(--space-md)",
            padding: "var(--space-xs) var(--space-sm)",
            backgroundColor: "rgba(239, 68, 68, 0.15)",
            border: "1px solid #ef4444",
            borderRadius: "var(--radius-sm)",
            color: "#fca5a5",
            fontSize: "var(--font-caption-size)",
          }}
        >
          {activeError}
        </div>
      )}

      {loading ? (
        <div
          role="status"
          aria-live="polite"
          style={{
            padding: "var(--space-md)",
            fontSize: "var(--font-body-sm-size)",
            color: "var(--ink-muted)",
            border: "1px dashed var(--border-subtle, rgba(255, 255, 255, 0.12))",
            borderRadius: "var(--radius-sm)",
            marginBottom: "var(--space-md)",
          }}
        >
          Loading allowed senders...
        </div>
      ) : items.length === 0 ? (
        <div
          style={{
            padding: "var(--space-md)",
            fontSize: "var(--font-body-sm-size)",
            color: "var(--ink-muted)",
            border: "1px dashed var(--border-subtle, rgba(255, 255, 255, 0.12))",
            borderRadius: "var(--radius-sm)",
            marginBottom: "var(--space-md)",
            lineHeight: 1.5,
          }}
        >
          No allowed senders configured. Nothing is checked in Gmail until a sender is added.
        </div>
      ) : (
        <ul
          aria-label="Allowed sender addresses"
          style={{
            listStyle: "none",
            margin: "0 0 var(--space-md)",
            padding: 0,
            display: "flex",
            flexDirection: "column",
            gap: "var(--space-xs)",
          }}
        >
          {items.map((item) => (
            <li
              key={item.id}
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: "var(--space-sm)",
                flexWrap: "wrap",
                padding: "var(--space-sm) var(--space-md)",
                borderRadius: "var(--radius-sm)",
                border: "1px solid var(--border-subtle, rgba(255, 255, 255, 0.1))",
                backgroundColor: "rgba(255, 255, 255, 0.02)",
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: "var(--space-sm)", flexWrap: "wrap", minWidth: 0 }}>
                <span
                  style={{
                    fontSize: "var(--font-body-sm-size)",
                    color: "var(--ink)",
                    fontWeight: 500,
                    wordBreak: "break-all",
                  }}
                >
                  {item.senderAddress}
                </span>
                <span className="badge badge-neutral">
                  {item.parserLabel}
                </span>
              </div>
              <button
                type="button"
                onClick={() => handleRemove(item.id)}
                disabled={removingId === item.id || submitting}
                className="btn btn-secondary btn-sm"
                aria-label={`Remove ${item.senderAddress}`}
              >
                {removingId === item.id ? "Removing..." : "Remove"}
              </button>
            </li>
          ))}
        </ul>
      )}

      <form
        onSubmit={handleSubmit}
        noValidate
        style={{
          display: "flex",
          gap: "var(--space-md)",
          flexWrap: "wrap",
          alignItems: "flex-end",
        }}
      >
        <div className="form-group" style={{ flex: "2", minWidth: "220px", marginBottom: 0 }}>
          <label htmlFor="allowed-sender-email" className="form-label">
            Sender email address
          </label>
          <input
            id="allowed-sender-email"
            type="email"
            inputMode="email"
            placeholder="e.g. alerts@axis.bank.in"
            className="form-input"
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

        <div className="form-group" style={{ flex: "1", minWidth: "170px", marginBottom: 0 }}>
          <label htmlFor="allowed-sender-parser" className="form-label">
            Parser
          </label>
          <select
            id="allowed-sender-parser"
            className="form-select"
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
          className="btn btn-primary btn-sm"
          style={{ height: "42px" }}
          aria-label="Add allowed sender"
        >
          {submitting ? "Adding..." : "Add sender"}
        </button>
      </form>
    </div>
  );
}
