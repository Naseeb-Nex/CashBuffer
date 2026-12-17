# CashBuffer → Securo Port & Gap Analysis Plan

**Date:** 2026-12-17  
**Old product ref:** `origin/dev` (`854c448`)  
**Target base:** `origin/base/securo` (`51d8b40`, worktree `cp2-gap`, branch `cp2/gap-plan`)  
**Scope:** Read-only gap analysis and ordered port plan. No application code modified.

---

## 1. Feature & Endpoint Gap Matrix

| Old feature | Old endpoint(s) / file | Securo equivalent (path) or MISSING | Port approach | Size | Order |
|---|---|---|---|---|---|
| **Gmail OAuth connect / status / disconnect** | `GET /api/v1/ingress/gmail/{status,authorize,callback}`, `POST /api/v1/ingress/gmail/disconnect` (`app/api/gmail_oauth.py`, `app/services/gmail_oauth_service.py`, `oauth_credentials` table `004`/`007`) | **MISSING** (Securo has bank OAuth via `connections.py` + `WorkspaceProviderCredential` / `BankConnection`, and `PluginConnection` in `app/plugins/`, no Gmail OAuth) | New table `email_connections` (with `workspace_id`, Fernet/vault-encrypted tokens) + `/api/email-ingestion/gmail/*` routes (`current_writable_workspace`, `require_module_write`) + Settings `'Email transactions'` section | M | 1 |
| **OAuth token refresh daemon** | `oauth_refresh_daemon_loop` (`app/services/oauth_daemon.py`, started in `app/main.py` lifespan) | **MISSING** for Gmail (Securo uses Celery beat in `backend/app/worker.py` + `app/tasks/sync_tasks.py`) | Add Celery periodic task in `app/tasks/email_ingestion_tasks.py` (no standalone asyncio loop) | S | 1 |
| **Sender allowlist** | `GET/POST /api/v1/ingress/allowed-senders`, `DELETE /api/v1/ingress/allowed-senders/{sender_id}` (`app/api/ingress.py`, `ingress_allowed_senders` `017`) | **MISSING** | New table `email_allowed_senders` (`workspace_id`, `sender_address`, `parser_key`) + `/api/email-ingestion/allowed-senders` CRUD routes | S | 2 |
| **Per-bank email parsers + DKIM/SPF/DMARC check** | `apps/ingress/src/infrastructure/gmail/parsers/{registry.py,axis_bank.py,federal_bank.py,_utils.py}`, `app/email/parser.py`, `IngressSyncService` (`apps/ingress/src/application/sync_service.py`) | **MISSING** (Securo has CSV/XLSX/OFX/QIF/CAMT in `import_service.py` and PDF/image via LLM in `document_reader.py`) | New `app/services/email_parsers/` registry keyed by sender address/domain (`axis_bank`, `federal_bank`, extensible interface) + auth-results header check | M | 2 |
| **Ingress config, scheduler, manual "Check now", run history & 200-run retention** | `GET/PATCH /api/v1/ingress/config`, `POST /api/v1/ingress/trigger`, `GET /api/v1/ingress/runs`, `GET /api/v1/ingress/status` (`app/api/ingress.py`, `apps/ingress/src/application/scheduler_service.py`, `ingress_configs`/`ingress_runs`/`ingress_sync_state` `004`/`008`/`009`) | **MISSING** for email (Securo has `sync_connection` + Celery `sync_tasks.py` for bank syncs) | New tables `email_ingestion_configs`, `email_ingestion_runs` (pruned to 200 per workspace) + Celery task + `/api/email-ingestion/{config,trigger,runs,status}` + new `'Email ingestion'` page | M | 3 |
| **Email webhook & direct/batch ingestion** | `POST /api/v1/ingestion/{direct,batch,email-webhook,re-evaluate}` (`app/api/ingestion.py`) | **Partial**: `POST /api/transactions` (`transactions.py`), `POST /api/transactions/import` (`import_transactions.py`), `POST /api/rules/apply-all` (`rules.py`). `email-webhook` **MISSING** | Reuse `transaction_service.create_transaction` + `rule_service.apply_all_rules`; add optional `POST /api/email-ingestion/webhook` if needed | S | 3 |
| **19-category two-level taxonomy** | `DEFAULT_CATEGORIES` (19) + `DEFAULT_SUBCATEGORIES` (`app/services/category_seed.py`), `GET/POST /api/v1/categories`, `PATCH/DELETE /api/v1/categories/{id}` (`app/api/categories.py`, `003`/`011`/`018`) | **Covered structurally, different taxonomy**: `CategoryGroup` + `Category` (`api/categories.py`, `api/category_groups.py`, `app/data/default_categories.json` has 6 groups, 16 categories; `is_income`, `treat_as_transfer`, no `invest` kind) | Map 19 old categories + subcategories onto Securo `CategoryGroup` + `Category` (extend `default_categories.json` or ship CashBuffer default pack/seed; keep `treat_as_transfer` / `is_income`) | M | 4 |
| **Vendor key normalization & exact `vendor_rules` engine** | `normalize_vendor` (`app/domain/vendor_key.py`), `decide()` (`app/services/categorization_engine.py`), `GET/POST/PATCH/DELETE /api/v1/rules`, `POST /api/v1/rules/test` (`app/api/rules.py`) | **Covered (more general, lacks UPI/Indian VPA normalizer)**: `rule_engine.py` (nested `and`/`or` regex/contains), `rule_packs.py`, `POST /api/rules/{preview,apply-all,import,export}` | Port `normalize_vendor()` as a helper in `app/services/vendor_key.py`; add `vendor_key` condition field or fast-path lookup in `rule_service.py` / `Rule` | M | 4 |
| **Categorization backfill** | `app/services/categorization_backfill.py`, `scripts/categorization_backfill.py` | **Partial**: `POST /api/rules/apply-all` (`rules.py`) + `POST /api/category-fallback/run` (`category_fallback.py`) | Port unanimous-history rule-learning script/service targeting Securo `Rule` + `Transaction` | S | 4 |
| **Quarantine / Review Inbox (tx + unparsed emails, remember toggle, undo)** | `GET /api/v1/review/inbox`, `POST /api/v1/review/{tx_id}/resolve`, `POST /api/v1/review/emails/{id}/resolve`, `POST /api/v1/review/undo`, `GET /api/v1/review/auto-recent`, `GET /api/v1/ingestion/quarantine` (`app/api/review.py`, `app/api/ingestion.py`, `quarantined_emails`, `categorization_events` `010`/`012`) | **Partial**: `CategorySuggestionsQueue` + `/api/category-fallback/suggestions*` (`category_fallback.py`), `ReconciliationQueue` (`/api/reconciliation/suggestions*`), `ImportHistory` undo (`/api/import-logs/{id}`). **Unparsed email quarantine & batch `undo` MISSING** | New table `quarantined_emails` (`workspace_id`, `external_message_id`, `sender`, `error_reason`, `resolved`) + `EmailReviewInbox` (or extend `/rules?tab=queue` + `'Email ingestion'` page) + batch undo audit | L | 5 |
| **Transactions CRUD & CSV/JSON export** | `GET/PATCH/DELETE /api/v1/transactions*`, `GET /api/v1/transactions/export.csv`, `GET /api/v1/export/{transactions,budget}` (`transactions.py`, `transactions_export.py`, `export.py`) | **Covered**: `api/transactions.py` (`GET /`, `/export`, `POST`, `PATCH`, `DELETE`, bulk ops), `api/export.py`, `accountant_export_service.py` | Reuse Securo `transactions.py` & `export.py` directly | — | — |
| **Analytics: overview, timeseries, categories, recurring** | `GET /api/v1/analytics/{overview,timeseries,categories,recurring}`, `GET /api/v1/transactions/summary` (`app/api/analytics.py`, `transactions.py`) | **Covered**: `GET /api/dashboard/{summary,spending-by-category,monthly-trend}`, `GET /api/reports/{net-worth,income-expenses,cash-flow,category-statement}`, `GET /api/forecast/{recurring,card-recurring,cashflow}` | Reuse Securo `dashboard.py`, `reports.py`, `forecast.py` (add period-over-period delta to `dashboard/summary` only if UI needs it) | S | 6 |
| **Analytics: top merchants & calendar heatmap** | `GET /api/v1/analytics/merchants` (`analytics.py` grouped by `vendor_key`); `CalendarHeatmap.tsx` (`apps/web`) | **Partial**: `GET /api/payees/{id}/summary` & `GET /api/transactions/calendar` (`transactions.py`) exist; **top-merchants aggregation endpoint MISSING**; `transaction-calendar-view.tsx` exists | Add `GET /api/reports/merchants` (or dashboard widget) grouping by `payee_id` / `normalize_vendor(description)`; wire heatmap widget if desired | S | 6 |
| **AI Financial Assistant chat & BYO-LLM** | `POST /api/v1/assistant/chat` (`app/api/assistant.py`), `GET/POST /api/v1/llm-config*` (`app/api/llm.py`), `apps/web/src/app/chat/page.tsx` | **Covered**: `app/agents/api/{chat,connections,conversations,runs,knowledge,memory,routines}.py`, `GlobalChatPanel` (`app-layout.tsx`), `pages/agents-list.tsx`, `pages/agent-detail.tsx`, `pages/agent-connections.tsx` | Reuse Securo `app/agents/` + `GlobalChatPanel`. Optionally port deterministic `[ACTION:CATEGORIZE]` fast-path as an agent tool | S | 7 |
| **Telegram chat connector & catch-up notifications** | `POST /api/v1/telegram/{webhook,unlink}`, `POST /api/v1/auth/link-telegram`, `POST /api/v1/notifications/catch-up` (`telegram.py`, `notifications.py`) | **Partial**: `api/notifications.py` + `notification_channels.py` (`Channel` registry, `in_app`); **Telegram webhook/bot MISSING** | Optional: add Telegram `Channel` in `notification_channels.py` if bot notifications are in scope | S | 7 |
| **Read-only MCP server** | `apps/mcp/` (`monthly_summary.py`, `recurring_bills.py`, `transactions.py`) | **Covered**: `mcp_server/` (18 tool modules, 50+ read + `propose_*` tools, `/api/agents/mcp-tokens`) | Reuse Securo `mcp_server/` directly | — | — |
| **Cash buffer / net buffer / runway** | `net_buffer`, `linked_accounts_count` in `GET /api/v1/transactions/summary` | **Covered (richer)**: `AccountReservedBalance` (`models/account_reserved_balance.py`), `Goal` (`api/goals.py`), `cashflow_forecast_service.py` (`runway_days`), `report_service.py` (`runway_date`) | Reuse `AccountReservedBalance` + `cashflow_forecast_service.runway_days` + `Goal`; surface as a Cash Buffer dashboard widget | S | 8 |
| **Auth modes (Kinde vs local) & user sync** | `GET /api/v1/auth/mode`, `POST /api/v1/auth/local/{register,login,refresh,logout,change-password}`, `POST /api/v1/auth/sync`, `GET /api/v1/auth/me` (`auth.py`, `auth_local.py`) | **Covered (no Kinde)**: `custom_auth.py`, `oidc_auth.py`, `two_factor.py`, `passkeys.py`, `password_reset.py`, `admin.py` (`registration-status`), `users/me` | Reuse Securo local + OIDC + 2FA + passkeys; drop Kinde-specific routes | — | — |
| **Settings UI** | `apps/web/src/app/settings/page.tsx` (Gmail connection, schedule, last check, allowed senders, direct ingestion, activity logs) | **Covered for workspace/admin/LLM, MISSING email ingestion**: `pages/workspace-settings.tsx`, `pages/admin/settings.tsx`, `pages/accounts.tsx` | Add `'Email transactions'` section to `workspace-settings.tsx` (or `accounts.tsx`) + new `'Email ingestion'` page | M | 1, 3 |

---

## 2. Ordered Work Packages

Follow Securo invariants for every package: `workspace_id` boundary (ADR 0002), `current_writable_workspace` / `require_module_write` (ADR 0003, 0005), `Numeric(15, 2)` / `Decimal` (ADR 0008), `app_today()` (ADR 0009), numbered Alembic migrations (ADR 0010), `access_token_scopes.py` mapping (ADR 0012), `docs/DESIGN.md` (ADR 0075), and full i18n keys in `frontend/src/locales/*.json`.

### WP1 — Gmail Connect in Settings (Size: M, Order: 1) — [x] Done (CP3)
- **Backend:**
  - [x] Add Alembic migration for `email_connections` (`id`, `workspace_id`, `user_id`, `provider='gmail'`, `account_email`, `encrypted_access_token`, `encrypted_refresh_token`, `expires_at`, `is_valid`, `last_error`, `created_at`, `updated_at`) using Fernet encryption (ADR 0019/vault pattern) and `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `EMAIL_INGESTION_ENABLED` settings in `backend/app/core/config.py` (ADR 0004: off by default).
  - [x] Add `app/api/email_ingestion.py` + `app/services/email_oauth_service.py`: `GET /api/email-ingestion/gmail/status`, `GET /api/email-ingestion/gmail/authorize` (HMAC-signed state), `GET /api/email-ingestion/gmail/callback`, `POST /api/email-ingestion/gmail/disconnect`, plus `POST /api/email-ingestion/trigger` ("Pull now").
  - [x] Add Celery periodic task in `app/tasks/email_ingestion_tasks.py` to refresh tokens expiring within 15 min (replaces `oauth_daemon.py`).
- **Frontend:**
  - [x] Add `'Email transactions'` section in `frontend/src/pages/workspace-settings.tsx` (guarded by `canWrite` and feature flag): connect/disconnect Gmail button, connected email status badge (`connected` / `needs_reconnect` / `not_connected`), last run timestamp/status, and "Pull now" button.

### WP2 — Sender Allowlist & Per-Bank Parser Interface (Size: M, Order: 2) — [x] Done (CP3)
- **Backend:**
  - [x] Add `email_allowed_senders` table (`workspace_id`, `sender_address` lowercase unique per workspace, `parser_key`, `is_active`) and CRUD endpoints under `/api/email-ingestion/allowed-senders`.
  - [x] Create `backend/app/services/email_parsers/`:
    - `base.py`: `EmailParser` protocol (`parser_key`, `display_name`, `default_senders`, `parse(raw_email) -> ParsedTransaction | None`).
    - `registry.py`: sender address/domain lookup (`parseaddr`) + `PARSERS_BY_KEY`.
    - Port `axis_bank.py` (`alerts@axis.bank.in`, `axis.bank.in`, `axisbank.com`) and `federal_bank.py` (`fedmail@cx.federal.bank.in`, `cx.federal.bank.in`) + `_utils.py`.
    - Port `Authentication-Results` (`mx.google.com;` DKIM/SPF/DMARC alignment) verification before parsing.

### WP3 — New `'Email ingestion'` Page & Sync Worker (Size: M, Order: 3) — [x] Done (CP3)
- **Backend:**
  - [x] Add `email_ingestion_configs` (`workspace_id`, `interval_minutes`, `is_enabled`, `next_run_at`, `last_run_at`, `manual_requested_at`, `last_error`), `email_ingestion_runs` (`workspace_id`, `trigger`, `started_at`, `finished_at`, `status`, `emails_checked`, `transactions_added`, `unparsed_count`, `error_kind`, `error_message` — prune >200 rows per workspace), and `quarantined_emails` (`workspace_id`, `external_message_id` unique per workspace for dedupe, `sender`, `received_at`, `error_reason`, `email_text`, `resolved`).
  - [x] Add Celery sync task in `app/tasks/email_ingestion_tasks.py` (`SyncEmailIngestionService`): queries Gmail `label:INBOX (from:...)`, verifies auth headers, dedupes by `external_message_id`, creates Securo `Transaction` via `transaction_service` (running `rule_service`, `fx_rate_service`, `recurring_detection_service`) or inserts `quarantined_emails`.
  - [x] Endpoints: `GET/PATCH /api/email-ingestion/config`, `GET /api/email-ingestion/runs`, `GET /api/email-ingestion/quarantine`, `POST /api/email-ingestion/quarantine/{id}/resolve`.
- **Frontend:**
  - [x] Register `email_ingestion` module in `frontend/src/lib/modules.ts` and `frontend/src/lib/nav-items.ts` (under Accounts group).
  - [x] Create `frontend/src/pages/email-ingestion.tsx` (route `/email-ingestion` in `App.tsx`): schedule controls (enable/pause, interval), allowed senders manager, run history/logs table, and quarantine/review list.

### WP4 — 19-Category Mapping, Vendor Key Normalization & Backfill (Size: M, Order: 4)
- **Category mapping:**
  - Map old CashBuffer's 19 top-level categories + subcategories (`app/services/category_seed.py`) onto Securo's `CategoryGroup` + `Category` (`app/data/default_categories.json`):
    - `Food` group: `Food & Dining`, `Groceries`
    - `Housing` group: `Housing & Rent`, `Utilities & Bills`
    - `Transport` group: `Transportation & Travel`
    - `Lifestyle` group: `Entertainment & Leisure`, `Healthcare & Fitness`, `Education`, `Personal Care`
    - `Income` group (`is_income=True`): `Salary & Income`, `Other Income`
    - `Other` group: `Shopping & Retail`, `EMI & Loans`, `Insurance`, `Fees & Charges`, `Cash Withdrawal`, `Gifts & Donations`, `Miscellaneous`, `Transfers & Card Payments` (`treat_as_transfer=True`), `Investments` (`treat_as_transfer=False` or dedicated flag/group)
  - Decide whether to ship this as a workspace seed option / built-in rule pack (`app/data/rule_packs/in.json`) or update `default_categories.json` with aliases.
- **Vendor key normalization & rules:**
  - Port `app/domain/vendor_key.py` (`normalize_vendor` stripping UPI/NEFT/IMPS/POS/ATM/city/ref tokens and flagging `is_person`) into `backend/app/services/vendor_key.py`.
  - Add `vendor_key` field support to `Rule` / `rule_engine.py` (or auto-generate exact-match `vendor_key` rules) so email-ingested transactions match deterministically without regex drift.
  - Port `categorization_backfill.py` as an idempotent service/CLI command creating Securo `Rule` rows from unanimous historical categories.

### WP5 — Review Inbox (Size: L, Order: 5)
- **Backend:**
  - Expose unified review endpoint `GET /api/email-ingestion/review-inbox` (or extend `/api/category-fallback/suggestions` + `/api/email-ingestion/quarantine`) returning uncategorized/flagged transactions with `review_reason` (`new_vendor`, `no_vendor`, `first_credit`, `conflict`) alongside unresolved `quarantined_emails`.
  - `POST /api/email-ingestion/review-inbox/{tx_id}/resolve`: sets category, optionally creates a `Rule` (`remember_vendor`, defaulting `false` for `is_person`), bulk-applies to matching pending transactions, and records a `batch_id` (extending `ImportLog` or a lightweight `ReviewBatchAudit` table) so `POST /api/email-ingestion/review-inbox/undo` reverts the batch and deletes any rule created by it.
- **Frontend:**
  - Add Review Inbox UI (tab in `pages/email-ingestion.tsx` or integrated into `pages/rules.tsx` `queue` tab): `All | Transactions | Emails | Auto-recent` filter, category picker, `Remember vendor` toggle, `Not spending` (marks `is_ignored` or transfer), `Undo` toast.

### WP6 — Analytics Gaps (Size: S, Order: 6)
- **Backend:**
  - Securo already covers `overview` (`dashboard/summary`), `timeseries` (`dashboard/monthly-trend`, `reports/income-expenses`), `categories` (`dashboard/spending-by-category`), and `recurring` (`forecast/recurring`).
  - Add `GET /api/reports/merchants` (top merchants grouped by `payee_id` or `normalize_vendor(description)` with count, total, share) and optional `compare=prev` delta fields on `dashboard/summary` if needed by UI.
- **Frontend:**
  - Add Top Merchants card/tab in `pages/reports.tsx` (or dashboard widget) and surface `CalendarHeatmap` using existing `GET /api/transactions/calendar` data.

### WP7 — Chat & Notification Gaps (Size: S, Order: 7)
- Securo's `app/agents/` + `mcp_server/` + `GlobalChatPanel` already cover streaming LLM chat, BYO-LLM `AgentConnection` (Fernet-encrypted), RAG knowledge, memory, routines, and `propose_*` transaction/category/rule mutations.
- **Remaining optional gaps:**
  - Add deterministic fast-path tool or prompt instruction for quick categorize/rule actions if low-latency non-LLM shortcuts are desired.
  - Add Telegram `Channel` to `backend/app/services/notification_channels.py` + `app/api/telegram.py` webhook only if Telegram bot support is required.

### WP8 — Cash Buffer Module Placement (Size: S, Order: 8)
- Securo already has the three building blocks for Cash Buffer:
  1. **Reserved / protected balances:** `AccountReservedBalance` (`models/account_reserved_balance.py`, synced by bank providers, excluded from spendable cash in `cashflow_forecast_service.py`).
  2. **Liquidity runway:** `cashflow_forecast_service.py` (`runway_days` via `GET /api/forecast/cashflow`) and `report_service.py` (`runway_date` via `GET /api/reports/cash-flow`).
  3. **Target buffer:** `Goal` (`api/goals.py`, `pages/goals.tsx`) tracking `account` or `net_worth` targets.
- **Placement:** Do **not** build a separate Cash Buffer backend table. Add a **Cash Buffer** dashboard widget (`components/dashboard-widgets.tsx`) and `/reports` summary card combining spendable liquid balance (`accounts` minus `AccountReservedBalance`), `runway_days`, and progress toward an emergency-fund `Goal`.

---

## 3. Risks & Decisions Needed

1. **Email-ingestion gating & secrets (ADR 0004, 0016):** Gmail OAuth + sync makes outbound calls to Google APIs. Needs `EMAIL_INGESTION_ENABLED` (default `false`), `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET`, and a superseding ADR for ADR 0016's outbound-call list. Also confirm whether tokens reuse `SECRET_KEY`-derived Fernet or `app/plugins/vault.py`.
2. **Worker topology:** Old app ran a separate `apps/ingress` asyncio daemon + `oauth_daemon.py` in FastAPI lifespan. Securo uses **Celery + Redis** (`app/worker.py`). Decision: consolidate email polling and OAuth refresh into Celery tasks rather than adding a new container.
3. **19-category taxonomy vs Securo `default_categories.json`:** Securo has 16 default categories (`CategoryGroup` -> `Category`) and no `invest` category kind (`investments` is under `other`). Decision: either seed CashBuffer's 19 categories + subcategories as a workspace template / `in.json` rule pack, or map `Investments` to `treat_as_transfer=False` under `other` group and preserve `CategoryGroup` as level 1.
4. **Kinde auth retirement:** Old app supported `AUTH_MODE=kinde|local`. Securo supports local JWT, TOTP 2FA, WebAuthn passkeys, and generic OIDC (`oidc_auth.py`). Decision: retire Kinde-specific routes (`apps/web/src/app/api/auth/[kindeAuth]`) and use Securo OIDC if external SSO is needed.
5. **Quarantined email PII & retention:** Storing raw `email_text` in `quarantined_emails` introduces PII retention requirements. Decide retention window (e.g., auto-purge resolved emails after 30 days) and whether `email_url` (`https://mail.google.com/mail/u/0/#inbox/<id>`) alone suffices for unparsed emails.
6. **Review Inbox vs `CategorySuggestionsQueue`:** Securo already has `/rules?tab=queue` (`CategoryFallbackRow` + `ReconciliationQueue`). Decide whether email-ingested `needs_review` items live in `/email-ingestion` or share `/rules?tab=queue` to avoid two competing review queues.
7. **Access token scopes & contract tests:** Every new `/api/email-ingestion/*` route must be registered in `backend/app/core/access_token_scopes.py` (ADR 0012), covered by `current_writable_workspace` (ADR 0003), and added to `backend/tests/api_contract/baseline.json`.
8. **Not verified in this pass:** Exact Alembic head revision number and `frontend/src/locales/` non-English key count were not checked (no code/migration edits were in scope).
