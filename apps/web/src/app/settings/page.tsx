"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { INGRESS_INTERVAL_OPTIONS } from "@/features/ingress/domain/referentials/ingress.referentials";
import {
  formatFriendlyDateTime,
  formatFriendlyNextRun,
  getExecutionStatusBadge,
  getGmailCardState,
  mapGmailApiError,
  mapOAuthErrorMessage,
  sanitizeErrorMessage,
} from "@/features/ingress/domain/ingress.service";
import { IngressIntervalMinutes, IngressRun } from "@/features/ingress/domain/ingress.model";
import { useIngress } from "@/features/ingress/infrastructure/hooks/useIngress";
import { validateTransactionInput } from "@/features/transactions/domain/transaction.service";
import { useTransactions } from "@/features/transactions/infrastructure/hooks/useTransactions";

export default function SettingsPage() {
  const {
    config,
    status,
    gmailStatus,
    gmailConfigError,
    runs,
    totalRuns,
    runsLoading,
    fetchRuns,
    loading,
    syncing,
    error,
    notice,
    refresh,
    updateConfig,
    triggerSync,
    connectGmail,
    disconnectGmail,
  } = useIngress();
  const { createTransaction } = useTransactions();

  const [savingSchedule, setSavingSchedule] = useState(false);
  const [connectingGmail, setConnectingGmail] = useState(false);
  const [disconnectingGmail, setDisconnectingGmail] = useState(false);
  const [showDisconnectModal, setShowDisconnectModal] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionNotice, setActionNotice] = useState<string | null>(null);
  const [noticeDismissed, setNoticeDismissed] = useState(false);

  // Quick Direct Ingestion state
  const [vendorInput, setVendorInput] = useState("");
  const [amountInput, setAmountInput] = useState("");
  const [isInflowInput, setIsInflowInput] = useState(false);
  const [ingestError, setIngestError] = useState<string | null>(null);
  const [submittingIngest, setSubmittingIngest] = useState(false);

  const syncingRef = useRef(false);
  const noticeTimerRef = useRef<NodeJS.Timeout | null>(null);
  const disconnectCancelRef = useRef<HTMLButtonElement | null>(null);

  const clearNoticeTimer = useCallback(() => {
    if (noticeTimerRef.current) {
      clearTimeout(noticeTimerRef.current);
      noticeTimerRef.current = null;
    }
  }, []);

  const showActionNotice = useCallback(
    (msg: string) => {
      clearNoticeTimer();
      setNoticeDismissed(false);
      setActionNotice(msg);
      noticeTimerRef.current = setTimeout(() => {
        setActionNotice(null);
      }, 4000);
    },
    [clearNoticeTimer]
  );

  const handleAddTransaction = async (e: React.FormEvent) => {
    e.preventDefault();
    const amountNum = parseFloat(amountInput);
    const err = validateTransactionInput(amountNum, vendorInput);
    if (err) {
      setIngestError(err);
      return;
    }

    setIngestError(null);
    setSubmittingIngest(true);
    try {
      await createTransaction({
        amount: amountNum,
        vendorRaw: vendorInput.trim(),
        isInflow: isInflowInput,
        currency: "INR",
        autoCategorize: true,
      });
      setVendorInput("");
      setAmountInput("");
      setIsInflowInput(false);
      showActionNotice("Transaction recorded successfully.");
      refresh();
    } catch (err: unknown) {
      setIngestError(err instanceof Error ? err.message : "Failed to record transaction");
    } finally {
      setSubmittingIngest(false);
    }
  };

  // Clear timers on unmount
  useEffect(() => {
    return () => {
      clearNoticeTimer();
    };
  }, [clearNoticeTimer]);

  // Read query params from URL without triggering reload
  useEffect(() => {
    if (typeof window === "undefined") return;
    const searchParams = new URLSearchParams(window.location.search);
    const gmailParam = searchParams.get("gmail");
    const errorParam = searchParams.get("error");

    if (gmailParam === "connected") {
      showActionNotice("Gmail connected successfully.");
      refresh();
      const cleanUrl = window.location.pathname;
      window.history.replaceState({}, "", cleanUrl);
    } else if (errorParam) {
      const friendlyMsg = mapOAuthErrorMessage(errorParam);
      setActionError(friendlyMsg);
      const cleanUrl = window.location.pathname;
      window.history.replaceState({}, "", cleanUrl);
    }
  }, [showActionNotice, refresh]);

  // Focus modal cancel button when disconnect dialog opens
  useEffect(() => {
    if (showDisconnectModal) {
      disconnectCancelRef.current?.focus();
    }
  }, [showDisconnectModal]);

  const gmailCard = getGmailCardState(gmailStatus, gmailConfigError);
  const executionBadge = getExecutionStatusBadge(status?.status || config?.status);

  const isEnabled = config?.isEnabled ?? true;
  const intervalMinutes = (config?.intervalMinutes ?? 60) as IngressIntervalMinutes;

  const isGmailConnected = gmailCard.state === "connected";

  const handleToggleEnabled = async () => {
    if (!config || savingSchedule) return;
    setSavingSchedule(true);
    setActionError(null);
    try {
      const nextState = !isEnabled;
      await updateConfig({ isEnabled: nextState });
      showActionNotice(
        nextState ? "Automated email checks enabled." : "Automated email checks paused."
      );
    } catch (err: unknown) {
      setActionError(sanitizeErrorMessage(err));
    } finally {
      setSavingSchedule(false);
    }
  };

  const handleIntervalChange = async (e: React.ChangeEvent<HTMLSelectElement>) => {
    const newInterval = Number(e.target.value) as IngressIntervalMinutes;
    if (!config || savingSchedule) return;
    setSavingSchedule(true);
    setActionError(null);
    try {
      await updateConfig({ intervalMinutes: newInterval });
      showActionNotice("Check schedule updated.");
    } catch (err: unknown) {
      setActionError(sanitizeErrorMessage(err));
    } finally {
      setSavingSchedule(false);
    }
  };

  const handleTriggerNow = async () => {
    if (syncing || loading || syncingRef.current) return;
    syncingRef.current = true;
    setActionError(null);
    try {
      await triggerSync();
      showActionNotice("Email check completed.");
    } catch (err: unknown) {
      setActionError(sanitizeErrorMessage(err));
    } finally {
      syncingRef.current = false;
    }
  };

  const handleConnectGmail = async () => {
    if (connectingGmail) return;
    setConnectingGmail(true);
    setActionError(null);
    try {
      const authUrl = await connectGmail();
      if (authUrl) {
        window.location.href = authUrl;
      }
    } catch (err: unknown) {
      setActionError(mapGmailApiError(err));
      setConnectingGmail(false);
    }
  };

  const handleDisconnectGmail = async () => {
    if (disconnectingGmail) return;
    setDisconnectingGmail(true);
    setActionError(null);
    try {
      await disconnectGmail();
      setShowDisconnectModal(false);
      showActionNotice("Gmail disconnected successfully.");
    } catch (err: unknown) {
      setShowDisconnectModal(false);
      setActionError(mapGmailApiError(err));
    } finally {
      setDisconnectingGmail(false);
    }
  };

  const handleRefresh = async () => {
    clearNoticeTimer();
    setActionNotice(null);
    setActionError(null);
    setNoticeDismissed(false);
    await refresh();
  };

  const displayedNotice = !noticeDismissed ? actionNotice || notice : null;

  return (
    <div className="app-container" style={{ maxWidth: "960px" }}>
      <header className="page-header">
        <div>
          <h1 className="page-title">Settings</h1>
          <p className="page-subtitle">
            Manage your household transaction imports and configuration
          </p>
        </div>
        <div>
          <button
            type="button"
            onClick={handleRefresh}
            disabled={loading || syncing}
            className="btn btn-secondary btn-sm"
            aria-label="Refresh settings status"
          >
            {loading ? "Refreshing..." : "Refresh"}
          </button>
        </div>
      </header>

      {/* Action alerts and notices with auto-dismiss and manual dismiss */}
      {displayedNotice && (
        <div
          role="status"
          aria-live="polite"
          className="notice-box"
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            gap: "var(--space-md)",
          }}
        >
          <span>{displayedNotice}</span>
          <button
            type="button"
            onClick={() => {
              clearNoticeTimer();
              setActionNotice(null);
              setNoticeDismissed(true);
            }}
            className="btn btn-secondary btn-sm"
            style={{
              minHeight: "26px",
              padding: "2px 8px",
              fontSize: "12px",
              lineHeight: 1,
            }}
            aria-label="Dismiss notice"
          >
            ✕
          </button>
        </div>
      )}

      {(error || actionError) && (
        <div role="alert" aria-live="assertive" className="alert-box">
          {actionError || sanitizeErrorMessage(error)}
        </div>
      )}

      {/* SECTION: Email transactions */}
      <section className="settings-section" aria-labelledby="section-email-transactions">
        <div className="settings-section-header">
          <h2 id="section-email-transactions" className="settings-section-title">
            Email transactions
          </h2>
          <p className="settings-section-subtitle">
            Automatically add transactions from your email.
          </p>
          <p className="settings-context-note">
            Currently reads Axis Bank emails.
          </p>
        </div>

        {/* 2x2 Grid of primary cards */}
        <div className="settings-grid">
          {/* Card 1: Connection */}
          <div className="card settings-card" aria-labelledby="card-connection-heading">
            <div className="settings-card-header">
              <h3 id="card-connection-heading" className="card-title">
                Connection
              </h3>
              <span className={`badge ${gmailCard.badgeClass}`} aria-label={`Status: ${gmailCard.label}`}>
                {gmailCard.label}
              </span>
            </div>
            <div className="settings-card-body">
              {gmailCard.state === "connected" && gmailCard.accountEmail ? (
                <div>
                  <div style={{ fontSize: "var(--font-caption-size)", color: "var(--ink-muted)", marginBottom: "var(--space-2xs)" }}>
                    Connected account
                  </div>
                  <div style={{ fontSize: "var(--font-body-base-size)", color: "var(--ink)", fontWeight: 500, wordBreak: "break-all" }}>
                    {gmailCard.accountEmail}
                  </div>
                </div>
              ) : (
                <p style={{ margin: 0, fontSize: "var(--font-body-sm-size)", color: "var(--ink-muted)", lineHeight: 1.5 }}>
                  {gmailCard.message}
                </p>
              )}
            </div>
            <div className="settings-card-footer">
              {gmailCard.state === "connected" ? (
                <button
                  type="button"
                  onClick={() => setShowDisconnectModal(true)}
                  disabled={disconnectingGmail || loading}
                  className="btn btn-secondary btn-sm"
                  aria-label="Disconnect Gmail"
                >
                  {disconnectingGmail ? "Disconnecting..." : "Disconnect"}
                </button>
              ) : (
                <button
                  type="button"
                  onClick={handleConnectGmail}
                  disabled={!gmailCard.isActionable || connectingGmail || loading}
                  className="btn btn-primary btn-sm"
                  aria-disabled={!gmailCard.isActionable}
                  aria-label={gmailCard.buttonLabel}
                >
                  {connectingGmail ? "Connecting..." : gmailCard.buttonLabel}
                </button>
              )}
            </div>
          </div>

          {/* Card 2: Schedule */}
          <div className="card settings-card" aria-labelledby="card-schedule-heading">
            <div className="settings-card-header">
              <h3 id="card-schedule-heading" className="card-title">
                Schedule
              </h3>
              <button
                type="button"
                role="switch"
                aria-checked={isEnabled}
                aria-label="Toggle automated email checks"
                disabled={savingSchedule || loading}
                onClick={handleToggleEnabled}
                className="switch-control"
              >
                <span className="switch-track">
                  <span className="switch-thumb" />
                </span>
                <span style={{ fontSize: "var(--font-caption-size)", color: "var(--ink-muted)" }}>
                  {isEnabled ? "Enabled" : "Paused"}
                </span>
              </button>
            </div>
            <div className="settings-card-body">
              {!isGmailConnected && (
                <p style={{ margin: 0, fontSize: "var(--font-caption-size)", color: "var(--amber-accent)", lineHeight: 1.4 }}>
                  Connect Gmail first to start checking your email.
                </p>
              )}
              <div className="form-group" style={{ marginBottom: "var(--space-sm)" }}>
                <label htmlFor="check-interval-select" className="form-label">
                  Check my email every
                </label>
                <select
                  id="check-interval-select"
                  className="form-select"
                  value={intervalMinutes}
                  onChange={handleIntervalChange}
                  disabled={savingSchedule || loading}
                >
                  {INGRESS_INTERVAL_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>
              <div style={{ fontSize: "var(--font-caption-size)", color: "var(--ink-muted)" }}>
                Next check:{" "}
                <span
                  style={{ color: "var(--ink)", fontWeight: 500 }}
                  title={config?.nextRunAt || undefined}
                >
                  {formatFriendlyNextRun(config?.nextRunAt, isEnabled)}
                </span>
              </div>
            </div>
            <div className="settings-card-footer">
              <button
                type="button"
                onClick={handleTriggerNow}
                disabled={syncing || loading}
                className="btn btn-primary btn-sm"
                aria-label="Trigger email check now"
              >
                {syncing ? "Checking now..." : "Check now"}
              </button>
            </div>
          </div>


          {/* Card 3: Last Check */}
          <div className="card settings-card" aria-labelledby="card-last-check-heading">
            <div className="settings-card-header">
              <h3 id="card-last-check-heading" className="card-title">
                Last Check
              </h3>
              <span className={`badge ${executionBadge.badgeClass}`} aria-label={`Check state: ${executionBadge.label}`}>
                {executionBadge.label}
              </span>
            </div>
            <div className="settings-card-body">
              <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-xs)" }}>
                <div style={{ fontSize: "var(--font-caption-size)", color: "var(--ink-muted)" }}>
                  Last run time
                </div>
                <div
                  style={{ fontSize: "var(--font-heading-sm-size)", color: "var(--ink)" }}
                  title={status?.lastRunAt || undefined}
                >
                  {formatFriendlyDateTime(status?.lastRunAt)}
                </div>
              </div>

              <div style={{ marginTop: "var(--space-sm)" }}>
                <div style={{ fontSize: "var(--font-caption-size)", color: "var(--ink-muted)" }}>
                  Total transactions added so far
                </div>
                <div className="card-value" style={{ fontSize: "var(--font-display-md-size)" }}>
                  {status?.totalProcessed ?? 0}
                </div>
              </div>

              {status?.lastError && (
                <div
                  role="alert"
                  style={{
                    marginTop: "var(--space-sm)",
                    padding: "var(--space-xs) var(--space-sm)",
                    backgroundColor: "rgba(239, 68, 68, 0.15)",
                    border: "1px solid #ef4444",
                    borderRadius: "var(--radius-sm)",
                    color: "#fca5a5",
                    fontSize: "var(--font-caption-size)",
                  }}
                >
                  {sanitizeErrorMessage(status.lastError)}
                </div>
              )}
            </div>
          </div>

          {/* Card 4: What We Found */}
          <div className="card settings-card" aria-labelledby="card-found-heading">
            <div className="settings-card-header">
              <h3 id="card-found-heading" className="card-title">
                What We Found
              </h3>
            </div>
            <div className="settings-card-body">
              <p style={{ margin: 0, fontSize: "var(--font-body-sm-size)", color: "var(--ink-muted)" }}>
                Emails checked: <strong style={{ color: "var(--ink)" }}>{status?.totalProcessed ?? 0}</strong>
              </p>
              <p style={{ margin: 0, fontSize: "var(--font-caption-size)", color: "var(--ink-muted)" }}>
                Transactions needing categorization or manual confirmation are held for review.
              </p>
            </div>
            <div className="settings-card-footer">
              <Link href="/quarantine" className="btn btn-secondary btn-sm">
                Open Quarantine Review →
              </Link>
            </div>
          </div>
        </div>

        {/* Quick Direct Ingestion */}
        <div className="card" style={{ marginBottom: "var(--space-lg)" }} aria-labelledby="add-tx-heading">
          <div className="card-title" id="add-tx-heading" style={{ marginBottom: "var(--space-md)" }}>
            Quick Direct Ingestion
          </div>
          {ingestError && (
            <div role="alert" style={{ color: "#ef4444", fontSize: "var(--font-caption-size)", marginBottom: "var(--space-sm)", opacity: 0.95 }}>
              {ingestError}
            </div>
          )}
          <form onSubmit={handleAddTransaction} style={{ display: "flex", gap: "var(--space-md)", flexWrap: "wrap", alignItems: "flex-end" }}>
            <div className="form-group" style={{ flex: "2", minWidth: "200px", marginBottom: 0 }}>
              <label htmlFor="tx-vendor" className="form-label">Vendor / Narration</label>
              <input
                id="tx-vendor"
                type="text"
                placeholder="e.g. Swiggy, Netflix, Salary"
                className="form-input"
                value={vendorInput}
                onChange={(e) => setVendorInput(e.target.value)}
                required
              />
            </div>
            <div className="form-group" style={{ flex: "1", minWidth: "130px", marginBottom: 0 }}>
              <label htmlFor="tx-amount" className="form-label">Amount (INR)</label>
              <input
                id="tx-amount"
                type="number"
                step="0.01"
                min="0.01"
                placeholder="0.00"
                className="form-input"
                value={amountInput}
                onChange={(e) => setAmountInput(e.target.value)}
                required
              />
            </div>
            <div className="form-group" style={{ marginBottom: 0, justifyContent: "center" }}>
              <label className="form-label" style={{ display: "flex", alignItems: "center", gap: "var(--space-xs)", cursor: "pointer", height: "42px" }}>
                <input
                  type="checkbox"
                  checked={isInflowInput}
                  onChange={(e) => setIsInflowInput(e.target.checked)}
                />
                <span>Inflow (Income)</span>
              </label>
            </div>
            <button type="submit" disabled={submittingIngest} className="btn btn-primary btn-sm" style={{ height: "42px" }}>
              {submittingIngest ? "Ingesting..." : "Record Transaction"}
            </button>
          </form>
        </div>

          {/* Card 5: Logs */}
          <div className="card" aria-labelledby="card-logs-heading">
            <div className="card-title" id="card-logs-heading" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              Activity Logs
              {syncing && <span style={{ fontSize: "var(--font-caption-size)", color: "var(--ink-muted)" }}>Checking...</span>}
            </div>
            {runs.length === 0 && !runsLoading ? (
              <div className="settings-placeholder-box">
                <p style={{ margin: 0, fontSize: "var(--font-body-sm-size)", color: "var(--ink)" }}>No checks yet.</p>
              </div>
            ) : (
              <div className="table-wrapper">
                <table>
                  <thead>
                    <tr style={{ fontSize: "var(--font-caption-size)", color: "var(--ink-muted)" }}>
                      <th style={{ padding: "var(--space-xs)" }}>Started</th>
                      <th style={{ padding: "var(--space-xs)" }}>Status</th>
                      <th style={{ padding: "var(--space-xs)" }}>Trigger</th>
                      <th style={{ padding: "var(--space-xs)" }}>Result</th>
                    </tr>
                  </thead>
                  <tbody>
                    {runs.map((run) => (
                      <tr key={run.id} style={{ borderTop: "1px solid var(--border-subtle)" }}>
                        <td style={{ padding: "var(--space-xs)", fontSize: "var(--font-caption-size)" }}>{formatFriendlyDateTime(run.startedAt)}</td>
                        <td style={{ padding: "var(--space-xs)" }}>
                          <span className={`badge ${run.status === 'success' ? 'badge-success' : run.status === 'partial' ? 'badge-warning' : 'badge-danger'}`}>
                            {run.status}
                          </span>
                        </td>
                        <td style={{ padding: "var(--space-xs)", fontSize: "var(--font-caption-size)", textTransform: "capitalize" }}>{run.trigger}</td>
                        <td style={{ padding: "var(--space-xs)", fontSize: "var(--font-caption-size)" }}>
                          {run.transactionsAdded} tx, {run.emailsChecked} emails
                          {run.errorMessage && <div style={{ color: "var(--ink-muted)", marginTop: "4px" }}>{run.errorKind}: {run.errorMessage}</div>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {runs.length < totalRuns && (
                  <button className="btn btn-secondary btn-sm" style={{ margin: "var(--space-sm)" }} onClick={() => fetchRuns(20, runs.length)} disabled={runsLoading}>
                    {runsLoading ? "Loading..." : "Load More"}
                  </button>
                )}
              </div>
            )}
          </div>
        </section>

      {/* Disconnect confirmation dialog */}
      {showDisconnectModal && (
        <div
          className="modal-backdrop"
          role="presentation"
          onClick={() => {
            if (!disconnectingGmail) setShowDisconnectModal(false);
          }}
        >
          <div
            className="modal-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="disconnect-modal-title"
            aria-describedby="disconnect-modal-desc"
            onClick={(e) => e.stopPropagation()}
          >
            <h3 id="disconnect-modal-title" className="modal-title">
              Disconnect Gmail?
            </h3>
            <p id="disconnect-modal-desc" className="modal-body">
              Automated email checks will stop until you reconnect your account.
            </p>
            <div className="modal-actions">
              <button
                ref={disconnectCancelRef}
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setShowDisconnectModal(false)}
                disabled={disconnectingGmail}
              >
                Cancel
              </button>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={handleDisconnectGmail}
                disabled={disconnectingGmail}
              >
                {disconnectingGmail ? "Disconnecting..." : "Disconnect Gmail"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

