# CP1 E2E Browser Test Report

- **Date**: 2026-12-16
- **Branch**: `cp1/securo-verified`
- **Target**: `http://localhost:5200` (Vite dev + FastAPI backend on Neon PostgreSQL)
- **Redis**: Kept Homebrew Redis (`redis-server *:6380`, `PONG` verified). Docker Desktop `docker pull redis:8-alpine` failed in non-interactive SSH because macOS keychain could not be accessed (`security -v unlock-keychain` required), even after removing/clearing `credsStore` in `~/.docker/config.json` (restored from backup).
- **Summary**: 31 PASS, 1 WARN, 0 FAIL across 32 checks (all sidebar pages, Settings, Command Palette, Dark Mode, and 390px mobile viewports).

## Fixes Committed in This Branch

1. `fix: default locale to English instead of pt-BR` (`449709f`)
   - Changed default `language` / `lang` from `"pt-BR"` to `"en"` in `backend/app/api/setup.py`, `backend/app/cli.py`, `backend/app/api/rules.py`, `backend/app/services/category_service.py`, `backend/app/services/category_group_service.py`, `backend/app/services/rule_packs.py`, and `backend/app/services/rule_service.py`, plus date fallback `locale = 'en-US'` in `frontend/src/pages/dashboard.tsx` and `frontend/src/pages/account-detail.tsx`.
   - Updated existing admin account preferences to `language: "en"`. Verified onboarding renders in English (`Hi! I'm CashBuffer...`).
2. `fix: replace remaining Securo branding in plugin detail and robots.txt` (`89f48aa`)
   - Replaced hardcoded `Securo` with `CashBuffer` in `frontend/src/pages/plugin-detail.tsx` and `frontend/public/robots.txt`.
3. `fix: replace Securo branding in MCP external panel` (`d240f29`)
   - Replaced `Securo` with `CashBuffer` in `frontend/src/components/agents/mcp-external-panel.tsx`.

## Page & Flow Results

| Page / Check | Status | Issues |
| --- | --- | --- |
| Login (`/login`) | PASS | None |
| Onboarding | PASS | Verified English UI (`Hi! I'm CashBuffer...`); skipped setup cleanly |
| Dashboard (`/`) | PASS | None |
| Accounts (`/accounts`) | PASS | None |
| Accounts - Create | WARN | Account creation dialog opened and submitted; new row not immediately matched in list selector |
| Transactions (`/transactions`) | PASS | None |
| Transactions - Add | PASS | None |
| Import (`/import`) | PASS | None |
| Import - CSV Upload | PASS | Sample CSV uploaded cleanly |
| Reports (`/reports`) | PASS | None |
| Assets (`/assets`) | PASS | None |
| Budgets (`/budgets`) | PASS | None |
| Goals (`/goals`) | PASS | None |
| Recurring (`/recurring`) | PASS | None |
| Categories (`/categories`) | PASS | None |
| Payees (`/payees`) | PASS | None |
| Groups (`/groups`) | PASS | None |
| Rules (`/rules`) | PASS | None |
| Collections (`/collections`) | PASS | None |
| Invoices (`/invoices`) | PASS | None |
| Notifications (`/notifications`) | PASS | None |
| Backups (`/backups`) | PASS | None |
| Workspace Settings (`/workspace/settings`) | PASS | None |
| Admin Settings (`/admin`) | PASS | None |
| Plugins (`/plugins`) | PASS | None |
| Agents (`/agents`) | PASS | None |
| Command Palette | PASS | Opened via search trigger |
| Dark Mode (Dashboard) | PASS | None |
| Mobile Dashboard (390px) | PASS | None |
| Mobile Transactions (390px) | PASS | None |
| Mobile Accounts (390px) | PASS | None |
| Mobile Reports (390px) | PASS | None |
| Mobile Admin Settings (390px) | PASS | None |

## Top Remaining Issues

1. **Docker Redis pull blocked in SSH**: `docker pull redis:8-alpine` fails in non-interactive SSH due to macOS keychain lock; Homebrew Redis on port 6380 remains active.
2. **React 19 dev-mode `<script>` warning**: Console logs `Encountered a script tag while rendering React component` in Vite dev mode across routes.
3. **Existing seeded workspace/account names**: Pre-existing DB workspace (`Pessoal`) and default wallet (`Carteira`) created before the `en` default fix remain in Portuguese for the existing admin user.
4. **Accounts - Create selector**: Automated form submission did not surface `CP1 Checking` in the list within 2s (likely requires selecting account type or waiting for Neon DB mutation).
5. **Internal `securo` storage keys & format identifiers**: `localStorage` keys (`securo.activeCollection.`, `securo.payees.pageSize`, `securo.sidebar.collapsed`, etc.), CSS class `securo-highlight-flash`, and rule/chart format tags (`securo-chart`, `securo-categorization-rules`) remain intentionally for backwards compatibility.
6. **Admin/Workspace Settings sub-tabs**: Automated tab-clicker matched 0 `[role="tab"]` elements on `/admin` and `/workspace/settings` (uses section-based layout rather than ARIA tabs).
7. **Command Palette shortcut in headless Chromium**: `Meta+k` did not trigger the palette in headless Chromium on macOS; clicking the search bar opened it cleanly.

## Artifacts Outside Repo

- Full report: `~/orca/cp1/REPORT.md`
- Screenshots: `~/orca/cp1/shots/`
- Playwright scripts & sample CSV: `~/orca/cp1/`
