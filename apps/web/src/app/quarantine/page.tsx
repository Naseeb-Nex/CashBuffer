"use client";

import { AutoRecentRow } from "@/features/review-inbox/components/AutoRecentRow";
import { EmailRow } from "@/features/review-inbox/components/EmailRow";
import { EmptyState } from "@/features/review-inbox/components/EmptyState";
import { ErrorState } from "@/features/review-inbox/components/ErrorState";
import { InboxRow } from "@/features/review-inbox/components/InboxRow";
import { UndoToast } from "@/features/review-inbox/components/UndoToast";
import { rememberDefault } from "@/features/review-inbox/domain/mappers";
import { useReviewInbox } from "@/features/review-inbox/hooks/useReviewInbox";
import {
  Card,
  CardHeader,
  GlassCard,
  Pill,
  Segmented,
} from "@/shared/infrastructure/components/ui";
import styles from "./Quarantine.module.css";

export default function QuarantinePage() {
  const {
    items,
    total,
    tab,
    setTab,
    autoItems,
    categories,
    loading,
    error,
    remember,
    setRemember,
    selectedCategory,
    setSelectedCategory,
    notSpendingCategory,
    undoState,
    resolve,
    notSpending,
    markHandled,
    fixAuto,
    undo,
    dismissUndo,
    refresh,
  } = useReviewInbox();

  const isInitialLoading = loading && items.length === 0 && autoItems.length === 0;
  const emailCount = items.filter((item) => item.kind === "email").length;
  const txCount = items.length - emailCount;

  return (
    <div className={styles.page}>
      <div className={styles.header}>
        <div className={styles.titleGroup}>
          <h1 className={styles.title}>Review inbox</h1>
          <p className={styles.subtitle}>
            Verify new vendors, unparsed alerts, and recent auto-categorizations
          </p>
        </div>
        <button
          type="button"
          onClick={() => refresh()}
          disabled={loading}
          className={styles.refreshBtn}
          aria-label="Refresh review inbox"
        >
          <svg
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
            className={loading ? styles.refreshSpin : undefined}
          >
            <path d="M21 12a9 9 0 1 1-2.64-6.36" />
            <path d="M21 3v6h-6" />
          </svg>
          {loading ? "Refreshing…" : "Refresh"}
        </button>
      </div>

      <div className={styles.heroGrid}>
        <GlassCard className={styles.heroCard}>
          <CardHeader
            title="Needs review"
            action={
              <Pill tone="light">
                {total === 0 ? "All caught up" : `${total} pending`}
              </Pill>
            }
          />
          <div className={styles.heroBody}>
            <span className={styles.heroFigure}>{total}</span>
            <div className={styles.heroMeta}>
              <Pill tone="light">
                {txCount === 1 ? "1 transaction" : `${txCount} transactions`}
              </Pill>
              <Pill tone="light">
                {emailCount === 1 ? "1 alert" : `${emailCount} alerts`}
              </Pill>
            </div>
          </div>
        </GlassCard>

        <Card className={styles.statCard}>
          <CardHeader
            title="Auto-categorized"
            action={<Pill>Recent</Pill>}
          />
          <div>
            <div className={styles.statFigure}>{autoItems.length}</div>
            <p className={styles.statSub}>Available to review or override</p>
          </div>
        </Card>

        <Card className={styles.statCard}>
          <CardHeader
            title="Active categories"
            action={<Pill>Rules</Pill>}
          />
          <div>
            <div className={styles.statFigure}>{categories.length}</div>
            <p className={styles.statSub}>Ready for vendor assignment</p>
          </div>
        </Card>
      </div>

      <div className={styles.toolbar}>
        <Segmented
          ariaLabel="Review inbox views"
          value={tab}
          onChange={(value) => setTab(value as "review" | "auto")}
          options={[
            { value: "review", label: `Needs review (${total})` },
            { value: "auto", label: "Recently auto-categorized" },
          ]}
        />
        <span className={styles.toolbarHint}>
          {tab === "review"
            ? `${items.length} shown in queue`
            : `${autoItems.length} recent items`}
        </span>
      </div>

      {error && (
        <div className={styles.errorWrap}>
          <ErrorState message={error} onRetry={refresh} retrying={loading} />
        </div>
      )}

      {isInitialLoading ? (
        <Card className={styles.loadingCard}>
          <div role="status" aria-live="polite">
            <p className={styles.loadingText}>Loading review inbox…</p>
          </div>
        </Card>
      ) : tab === "review" ? (
        <section
          id="ri-panel-review"
          role="tabpanel"
          aria-label={`Needs review (${total})`}
        >
          {items.length === 0 ? (
            !error && <EmptyState />
          ) : (
            <div className={styles.list}>
              {items.map((item) =>
                item.kind === "email" ? (
                  <EmailRow
                    key={`email-${item.id}`}
                    item={item}
                    onMarkHandled={markHandled}
                  />
                ) : (
                  <InboxRow
                    key={`tx-${item.id}`}
                    item={item}
                    categories={categories}
                    selectedCategoryId={selectedCategory[item.id]}
                    remember={remember[item.id] ?? rememberDefault(item)}
                    notSpendingCategory={notSpendingCategory}
                    onSelectCategory={setSelectedCategory}
                    onToggleRemember={setRemember}
                    onApprove={resolve}
                    onNotSpending={notSpending}
                  />
                )
              )}
            </div>
          )}
        </section>
      ) : (
        <section
          id="ri-panel-auto"
          role="tabpanel"
          aria-label="Recently auto-categorized"
        >
          {autoItems.length === 0 ? (
            !error && (
              <EmptyState
                title="All caught up"
                subtitle="No recently auto-categorized transactions."
              />
            )
          ) : (
            <div className={styles.list}>
              {autoItems.map((item) => (
                <AutoRecentRow
                  key={`auto-${item.id}`}
                  item={item}
                  categories={categories}
                  onFixAuto={fixAuto}
                />
              ))}
            </div>
          )}
        </section>
      )}

      <UndoToast
        undoState={undoState}
        onUndo={undo}
        onDismiss={dismissUndo}
      />
    </div>
  );
}
