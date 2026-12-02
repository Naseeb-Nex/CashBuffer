"use client";

import { AutoRecentRow } from "@/features/review-inbox/components/AutoRecentRow";
import { EmailRow } from "@/features/review-inbox/components/EmailRow";
import { EmptyState } from "@/features/review-inbox/components/EmptyState";
import { ErrorState } from "@/features/review-inbox/components/ErrorState";
import { InboxRow } from "@/features/review-inbox/components/InboxRow";
import { UndoToast } from "@/features/review-inbox/components/UndoToast";
import { rememberDefault } from "@/features/review-inbox/domain/mappers";
import { useReviewInbox } from "@/features/review-inbox/hooks/useReviewInbox";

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

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Review inbox</h1>
          <p className="page-subtitle">
            Verify new vendors, unparsed alerts, and recent auto-categorizations
          </p>
        </div>
        <button
          type="button"
          onClick={() => refresh()}
          disabled={loading}
          className="btn btn-secondary btn-sm"
          aria-label="Refresh review inbox"
        >
          {loading ? "Refreshing…" : "Refresh"}
        </button>
      </div>

      <div className="ri-tabs" role="tablist" aria-label="Review inbox views">
        <button
          type="button"
          role="tab"
          id="ri-tab-review"
          aria-selected={tab === "review"}
          aria-controls="ri-panel-review"
          className="ri-tab"
          onClick={() => setTab("review")}
        >
          Needs review ({total})
        </button>
        <button
          type="button"
          role="tab"
          id="ri-tab-auto"
          aria-selected={tab === "auto"}
          aria-controls="ri-panel-auto"
          className="ri-tab"
          onClick={() => setTab("auto")}
        >
          Recently auto-categorized
        </button>
      </div>

      {error && (
        <div style={{ marginBottom: "var(--space-base)" }}>
          <ErrorState message={error} onRetry={refresh} retrying={loading} />
        </div>
      )}

      {isInitialLoading ? (
        <div className="ri-state-card" role="status" aria-live="polite">
          <p className="ri-state-text">Loading review inbox…</p>
        </div>
      ) : tab === "review" ? (
        <section
          id="ri-panel-review"
          role="tabpanel"
          aria-labelledby="ri-tab-review"
        >
          {items.length === 0 ? (
            !error && <EmptyState />
          ) : (
            <div className="ri-list">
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
          aria-labelledby="ri-tab-auto"
        >
          {autoItems.length === 0 ? (
            !error && (
              <EmptyState
                title="All caught up"
                subtitle="No recently auto-categorized transactions."
              />
            )
          ) : (
            <div className="ri-list">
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
