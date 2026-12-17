# CP1 E2E Browser Test Report (Verified Loaded Content)

- **Date**: 2026-12-17
- **Branch**: `cp1/securo-verified`
- **Target**: `http://localhost:5200` (Vite dev + FastAPI backend on Neon PostgreSQL)
- **Redis**: Kept Homebrew Redis (`redis-server *:6380`, `PONG` verified). `DOCKER_CONFIG=~/.docker-nocreds` (empty `config.json`, with `DOCKER_HOST=unix://$HOME/.docker/run/docker.sock`) still failed `docker pull redis:8-alpine` because macOS Docker Desktop invokes `docker-credential-osxkeychain`, which fails in non-interactive SSH (`keychain cannot be accessed`).
- **Demo Data Seeded**: 3 accounts (`CP1 Checking`, `High-Yield Savings`, `Wallet`), 24+ transactions across Oct–Dec 2026, 3 budgets (`Food & Dining $250`, `Groceries $450`, `Transport $150`), 1 goal (`Emergency Fund`), 1 recurring transaction (`Monthly Rent`).
- **Summary**: 25 PASS, 2 WARN, 3 FAIL (total 30; all 3 FAILs are disabled-by-default routes `/invoices`, `/plugins`, `/agents` redirecting to `/`). All enabled pages waited for `.animate-pulse`, `[data-slot="skeleton"]`, and `.animate-spin` to clear and asserted real loaded data.

## Fixes Committed in This Branch

1. `449709f` — `fix: default locale to English instead of pt-BR`
2. `89f48aa` — `fix: replace remaining Securo branding in plugin detail and robots.txt`
3. `d240f29` — `fix: replace Securo branding in MCP external panel`
4. `efaf8ac` — `docs: add CP1 E2E browser test report`
5. `806bd0d` — `fix: fall back to local data/backups when /app is read-only` (resolved `500 /api/backups` on macOS local runs)
6. DB data cleanup: Renamed existing workspace `Pessoal` → `Personal`, default account `Carteira` → `Wallet`, and translated seeded Portuguese category & group names to English.

## Page & Flow Results

| Page / Check | Status | Issues |
| --- | --- | --- |
| Login (`/login`) | PASS | None |
| Dashboard (`/`) | PASS | Real data verified (`$12,891.53`, `CP1 Checking`, `High-Yield Savings`, `Wallet`) |
| Accounts (`/accounts`) | PASS | Real accounts verified (`CP1 Checking`, `High-Yield Savings`, `Wallet`) |
| Transactions (`/transactions`) | PASS | Real transactions verified (`December Salary`, `Whole Foods Market`, `Apartment Rent`) |
| Import (`/import`) | PASS | None |
| Import - CSV Upload | PASS | Sample CSV uploaded cleanly |
| Reports (`/reports`) | PASS | Real Net Worth chart & `$12,891.53` verified |
| Assets (`/assets`) | PASS | None |
| Budgets (`/budgets`) | PASS | Real budgets (`Groceries $450`, `Food & Dining $250`, `Transport $150`) & English groups verified |
| Goals (`/goals`) | PASS | `Emergency Fund` verified |
| Recurring (`/recurring`) | PASS | `Monthly Rent` verified |
| Categories (`/categories`) | PASS | English categories verified |
| Payees (`/payees`) | PASS | None |
| Groups (`/groups`) | PASS | None |
| Rules (`/rules`) | PASS | None |
| Collections (`/collections`) | PASS | None |
| Invoices (`/invoices`) | FAIL | Module disabled in `Personal` workspace; redirects to `/` |
| Notifications (`/notifications`) | PASS | None |
| Backups (`/backups`) | PASS | Fixed `500 /api/backups` read-only `/app` bug; page loads cleanly |
| Workspace Settings (`/workspace/settings`) | PASS | `Personal` workspace verified |
| Admin Settings (`/admin`) | WARN | `404 /api/admin/settings/{theme_color_light,theme_color_dark,credit_card_accounting_mode,use_provider_categories}` (unset optional keys) |
| Plugins (`/plugins`) | FAIL | `PLUGINS_ENABLED=false` by default; redirects to `/` |
| Agents (`/agents`) | FAIL | `AGENTS_ENABLED=false` by default; redirects to `/` |
| Command Palette | PASS | Opened via search trigger |
| Dark Mode (Dashboard) | PASS | Real data verified in dark theme |
| Mobile Dashboard (390px) | PASS | Real data verified (`December 2026`, `$`) |
| Mobile Transactions (390px) | PASS | Real transactions verified |
| Mobile Accounts (390px) | PASS | Real accounts verified |
| Mobile Reports (390px) | PASS | Real Net Worth chart verified |
| Mobile Admin Settings (390px) | WARN | Same unset `404 /api/admin/settings/*` keys |

## Artifacts Outside Repo

- Full report: `~/orca/cp1/REPORT.md`
- Screenshots: `~/orca/cp1/shots/` (`03-dashboard.png`, `07-reports.png`, `09-budgets.png`, etc.)
- Playwright scripts & seed script: `~/orca/cp1/`
