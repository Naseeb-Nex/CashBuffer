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
import { IngressIntervalMinutes } from "@/features/ingress/domain/ingress.model";
import { useIngress } from "@/features/ingress/infrastructure/hooks/useIngress";
import { AllowedSendersCard } from "@/features/ingress/ui/AllowedSendersCard";
import { validateTransactionInput } from "@/features/transactions/domain/transaction.service";
import { useTransactions } from "@/features/transactions/infrastructure/hooks/useTransactions";
import {
  Card,
  CardHeader,
  GlassCard,
  Pill,
} from "@/shared/infrastructure/components/ui";
import styles from "./SettingsPage.module.css";

function mapBadgeToTrend(badgeClass: string): "up" | "down" | "neutral" {
  if (badgeClass === "badge-success") return "up";
  if (badgeClass === "badge-danger") return "down";
  return "neutral";
}

export default function SettingsPage() {
  const {
    config,
    status,
    gmailStatus,
    gmailConfigError,
    allowedSenders,
    availableParsers,
    allowedSendersLoading,
    allowedSendersError,
    loading,
    syncing,
    error,
    notice,
    refresh,
    updateConfig,
    triggerSync,
    connectGmail,
    disconnectGmail,
    addAllowedSender,
    deleteAllowedSender,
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
    <div className={styles.page}>
      <header className={styles.pageHeader}>
        <div>
          <h1 className={styles.pageTitle}>Settings</h1>
          <p className={styles.pageSubtitle}>
            Manage your household transaction imports and configuration
          </p>
        </div>
        <div>
          <button
            type="button"
            onClick={handleRefresh}
            disabled={loading || syncing}
            className={styles.secondaryBtn}
            aria-label="Refresh settings status"
          >
            {loading ? "Refreshing..." : "Refresh"}
          </button>
        </div>
      </header>

      {/* Action alerts and notices with auto-dismiss and manual dismiss */}
      {displayedNotice && (
        <div role="status" aria-live="polite" className={styles.noticeBox}>
          <span>{displayedNotice}</span>
          <button
            type="button"
            onClick={() => {
              clearNoticeTimer();
              setActionNotice(null);
              setNoticeDismissed(true);
            }}
            className={styles.dismissBtn}
            aria-label="Dismiss notice"
          >
            ✕
          </button>
        </div>
      )}

      {(error || actionError) && (
        <div role="alert" aria-live="assertive" className={styles.alertBox}>
          {actionError || sanitizeErrorMessage(error)}
        </div>
      )}

      {/* SECTION: Email transactions */}
      <section className={styles.section} aria-labelledby="section-email-transactions">
        <div className={styles.sectionHeader}>
          <div className={styles.sectionTitleRow}>
            <h2 id="section-email-transactions" className={styles.sectionTitle}>
              Email transactions
            </h2>
            <Pill>Currently reads Axis Bank emails.</Pill>
          </div>
          <p className={styles.sectionSubtitle}>
            Automatically add transactions from your email.
          </p>
        </div>

        {/* 2x2 Grid of primary cards */}
        <div className={styles.grid}>
          {/* Card 1: Connection */}
          <Card className={styles.card}>
            <div aria-labelledby="card-connection-heading" className={styles.card}>
              <CardHeader
                title={<span id="card-connection-heading">Connection</span>}
                action={
                  <span aria-label={`Status: ${gmailCard.label}`}>
                    <Pill
                      trend={mapBadgeToTrend(gmailCard.badgeClass)}
                      className={gmailCard.badgeClass === "badge-warning" ? styles.warningPill : ""}
                    >
                      {gmailCard.label}
                    </Pill>
                  </span>
                }
              />
              <div className={styles.cardBody}>
                {gmailCard.state === "connected" && gmailCard.accountEmail ? (
                  <div>
                    <div className={styles.fieldLabel}>Connected account</div>
                    <div className={styles.accountEmail}>{gmailCard.accountEmail}</div>
                  </div>
                ) : (
                  <p className={styles.mutedText}>{gmailCard.message}</p>
                )}
              </div>
              <div className={styles.cardFooter}>
                {gmailCard.state === "connected" ? (
                  <button
                    type="button"
                    onClick={() => setShowDisconnectModal(true)}
                    disabled={disconnectingGmail || loading}
                    className={styles.secondaryBtn}
                    aria-label="Disconnect Gmail"
                  >
                    {disconnectingGmail ? "Disconnecting..." : "Disconnect"}
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={handleConnectGmail}
                    disabled={!gmailCard.isActionable || connectingGmail || loading}
                    className={styles.primaryBtn}
                    aria-disabled={!gmailCard.isActionable}
                    aria-label={gmailCard.buttonLabel}
                  >
                    {connectingGmail ? "Connecting..." : gmailCard.buttonLabel}
                  </button>
                )}
              </div>
            </div>
          </Card>

          {/* Card 2: Schedule */}
          <Card className={styles.card}>
            <div aria-labelledby="card-schedule-heading" className={styles.card}>
              <CardHeader
                title={<span id="card-schedule-heading">Schedule</span>}
                action={
                  <button
                    type="button"
                    role="switch"
                    aria-checked={isEnabled}
                    aria-label="Toggle automated email checks"
                    disabled={savingSchedule || loading}
                    onClick={handleToggleEnabled}
                    className={styles.switchControl}
                  >
                    <span className={styles.switchTrack}>
                      <span className={styles.switchThumb} />
                    </span>
                    <span>{isEnabled ? "Enabled" : "Paused"}</span>
                  </button>
                }
              />
              <div className={styles.cardBody}>
                {!isGmailConnected && (
                  <p className={styles.warningNote}>
                    Connect Gmail first to start checking your email.
                  </p>
                )}
                <div className={styles.formGroup}>
                  <label htmlFor="check-interval-select" className={styles.fieldLabel}>
                    Check my email every
                  </label>
                  <select
                    id="check-interval-select"
                    className={styles.select}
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
                <div className={styles.nextRunRow}>
                  Next check:{" "}
                  <span
                    className={styles.nextRunValue}
                    title={config?.nextRunAt || undefined}
                  >
                    {formatFriendlyNextRun(config?.nextRunAt, isEnabled)}
                  </span>
                </div>
              </div>
              <div className={styles.cardFooter}>
                <button
                  type="button"
                  onClick={handleTriggerNow}
                  disabled={syncing || loading}
                  className={styles.primaryBtn}
                  aria-label="Trigger email check now"
                >
                  {syncing ? "Checking now..." : "Check now"}
                </button>
              </div>
            </div>
          </Card>

          {/* Card 3: Last Check (Blue-Glass Hero Card) */}
          <GlassCard className={styles.card}>
            <div aria-labelledby="card-last-check-heading" className={styles.card}>
              <CardHeader
                title={<span id="card-last-check-heading">Last Check</span>}
                action={
                  <span aria-label={`Check state: ${executionBadge.label}`}>
                    <Pill tone="light">{executionBadge.label}</Pill>
                  </span>
                }
              />
              <div className={styles.cardBody}>
                <div>
                  <div className={styles.glassLabel}>Total transactions added so far</div>
                  <div className={styles.glassBigCount}>
                    {status?.totalTransactionsAdded ?? 0}
                  </div>
                </div>

                <div>
                  <div className={styles.glassLabel}>Last run time</div>
                  <div
                    className={styles.glassDate}
                    title={status?.lastRunAt || undefined}
                  >
                    {formatFriendlyDateTime(status?.lastRunAt)}
                  </div>
                </div>

                {status?.lastError && (
                  <div role="alert" className={styles.glassErrorBox}>
                    {sanitizeErrorMessage(status.lastError)}
                  </div>
                )}
              </div>
            </div>
          </GlassCard>

          {/* Card 4: What We Found */}
          <Card className={styles.card}>
            <div aria-labelledby="card-found-heading" className={styles.card}>
              <CardHeader
                title={<span id="card-found-heading">What We Found</span>}
                actionHref="/quarantine"
                actionAriaLabel="Open Quarantine Review"
              />
              <div className={styles.cardBody}>
                <div>
                  <div className={styles.fieldLabel}>Emails checked</div>
                  <div className={styles.metricValue}>{status?.totalProcessed ?? 0}</div>
                </div>
                <p className={styles.captionText}>
                  Transactions needing categorization or manual confirmation are held for review.
                </p>
              </div>
              <div className={styles.cardFooter}>
                <Link href="/quarantine" className={styles.secondaryBtn}>
                  Open Quarantine Review →
                </Link>
              </div>
            </div>
          </Card>
        </div>

        <AllowedSendersCard
          items={allowedSenders}
          parsers={availableParsers}
          loading={allowedSendersLoading}
          error={allowedSendersError}
          onAdd={(senderAddress, parserKey) => addAllowedSender({ senderAddress, parserKey })}
          onDelete={deleteAllowedSender}
        />

        {/* Quick Direct Ingestion */}
        <Card>
          <div aria-labelledby="add-tx-heading">
            <CardHeader title={<span id="add-tx-heading">Quick Direct Ingestion</span>} />
            {ingestError && (
              <div role="alert" className={styles.ingestError}>
                {ingestError}
              </div>
            )}
            <form onSubmit={handleAddTransaction} className={styles.ingestForm}>
              <div className={`${styles.formGroup} ${styles.ingestVendorField}`}>
                <label htmlFor="tx-vendor" className={styles.fieldLabel}>
                  Vendor / Narration
                </label>
                <input
                  id="tx-vendor"
                  type="text"
                  placeholder="e.g. Swiggy, Netflix, Salary"
                  className={styles.input}
                  value={vendorInput}
                  onChange={(e) => setVendorInput(e.target.value)}
                  required
                />
              </div>
              <div className={`${styles.formGroup} ${styles.ingestAmountField}`}>
                <label htmlFor="tx-amount" className={styles.fieldLabel}>
                  Amount (INR)
                </label>
                <input
                  id="tx-amount"
                  type="number"
                  step="0.01"
                  min="0.01"
                  placeholder="0.00"
                  className={styles.input}
                  value={amountInput}
                  onChange={(e) => setAmountInput(e.target.value)}
                  required
                />
              </div>
              <div>
                <label className={styles.checkboxLabel}>
                  <input
                    type="checkbox"
                    checked={isInflowInput}
                    onChange={(e) => setIsInflowInput(e.target.checked)}
                  />
                  <span>Inflow (Income)</span>
                </label>
              </div>
              <button
                type="submit"
                disabled={submittingIngest}
                className={`${styles.primaryBtn} ${styles.ingestSubmitBtn}`}
              >
                {submittingIngest ? "Ingesting..." : "Record Transaction"}
              </button>
            </form>
          </div>
        </Card>

        {/* Card 5: Logs */}
        <Card>
          <div aria-labelledby="card-logs-heading">
            <CardHeader title={<span id="card-logs-heading">Activity Logs</span>} />
            <div className={styles.placeholderBox}>
              <p className={styles.placeholderTitle}>Check history will appear here</p>
              <p className={styles.placeholderSubtitle}>Check history will be added soon.</p>
            </div>
          </div>
        </Card>
      </section>

      {/* Disconnect confirmation dialog */}
      {showDisconnectModal && (
        <div
          className={styles.modalBackdrop}
          role="presentation"
          onClick={() => {
            if (!disconnectingGmail) setShowDisconnectModal(false);
          }}
        >
          <div
            className={styles.modalDialog}
            role="dialog"
            aria-modal="true"
            aria-labelledby="disconnect-modal-title"
            aria-describedby="disconnect-modal-desc"
            onClick={(e) => e.stopPropagation()}
          >
            <h3 id="disconnect-modal-title" className={styles.modalTitle}>
              Disconnect Gmail?
            </h3>
            <p id="disconnect-modal-desc" className={styles.modalBody}>
              Automated email checks will stop until you reconnect your account.
            </p>
            <div className={styles.modalActions}>
              <button
                ref={disconnectCancelRef}
                type="button"
                className={styles.secondaryBtn}
                onClick={() => setShowDisconnectModal(false)}
                disabled={disconnectingGmail}
              >
                Cancel
              </button>
              <button
                type="button"
                className={styles.dangerBtn}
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

