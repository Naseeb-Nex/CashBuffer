# CashBuffer Design System & Engineering Conventions

> **Status:** Living reference of the design system, architecture culture, and nomenclature **as they currently exist** in the CashBuffer codebase (forked from [Securo](https://github.com/securo-finance/securo), AGPL-3.0).
> Frontend UI rules in [`docs/DESIGN.md`](docs/DESIGN.md) (ADR 0075) and repo-wide invariants in [`AGENTS.md`](AGENTS.md) remain authoritative; this document consolidates both alongside the backend and naming conventions observed in the code.

---

## 1. Product & Brand

- **Product name:** CashBuffer (`cashbuffer-frontend`, `cashbuffer-backend`, `charts/cashbuffer/`).
- **Tagline:** *"Your money in order, your mind at peace."* ([`README.md`](README.md))
- **License & attribution:** GNU Affero General Public License v3.0 ([`LICENSE`](LICENSE)). Based on Securo commit `73e963456551a51e903f9ed9037e4933093eeffc` ([`NOTICE.md`](NOTICE.md)); all modifications remain AGPL-3.0.
- **Logo mark:** [`ShellLogo`](frontend/src/components/shell-logo.tsx) — 32×32 rounded-square (`rx="7"`, `strokeWidth="2.5"`) SVG with monospace `"CB"` wordmark in `currentColor`.
- **Tone of voice & copy style** (observed in [`frontend/src/locales/en.json`](frontend/src/locales/en.json)):
  - **Calm, direct, plain-spoken:** Short sentences, active voice, contractions allowed in helper copy (*"Couldn't load your tokens."*, *"This can't be changed later."*).
  - **Transparent about privacy & self-hosting:** *"It runs on your own server, so your data stays yours."*
  - **No financial jargon without context:** Hints and helper text explain what a setting *does* rather than naming internal mechanics (e.g., *"The calendar this workspace keeps its books in. Balances, budgets and due dates turn over at midnight there."*).
  - **Error messages:** Honest, concise, never blame the user (*"Couldn't create the token."*, *"Could not update workspace"*).

---

## 2. Design Tokens

Defined in [`frontend/src/index.css`](frontend/src/index.css) (Tailwind CSS v4 `@theme inline` + `:root` / `.dark` CSS custom properties — no `tailwind.config.js` file; [`frontend/components.json`](frontend/components.json) sets `"tailwind.config": ""`) and extended by [`frontend/src/lib/themes.ts`](frontend/src/lib/themes.ts).

### Colors (Default Theme)

| Token | Light (`:root`) | Dark (`.dark`) | Role |
|---|---|---|---|
| `--background` | `#F8F9FB` | `#0C0D12` | Page canvas |
| `--foreground` | `#0F172A` | `#F0F0F5` | Primary body text |
| `--card` / `--popover` | `#FFFFFF` | `#16171F` | Elevated card & menu surfaces |
| `--primary` / `--ring` | `#6366F1` | `#818CF8` | Brand indigo, primary CTAs, focus ring |
| `--primary-foreground` | `#FFFFFF` | `#FFFFFF` | Text on primary |
| `--secondary` / `--muted` | `#F1F5F9` | `#252836` | Subtle fills & secondary buttons |
| `--muted-foreground` | `#64748B` | `#8A8F9E` | Secondary/caption text |
| `--accent` | `#EEF2FF` | `#1E1B4B` | Hover/active tint |
| `--accent-foreground` | `#4F46E5` | `#A5B4FC` | Text on accent |
| `--destructive` | `#F43F5E` | `#FB7185` | Delete/error/danger actions |
| `--destructive-foreground` | `#FFFFFF` | `#0C0D12` | Text on destructive |
| `--border` / `--input` | `#E8ECF1` | `#2A2D3A` | 1px hairlines & input borders |
| `--sidebar` | `#FFFFFF` | `#16171F` | Sidebar surface |
| `--sidebar-accent` | `#F1F5F9` | `#252836` | Sidebar hover/active row |
| `--sidebar-muted` | `#64748B` | `#8A8F9E` | Sidebar section labels |
| `--chart-income` | `#10B981` | `#10B981` | Money in / positive delta |
| `--chart-expense` | `#F43F5E` | `#F43F5E` | Money out / negative delta |
| `--chart-muted` | `#94A3B8` | `#94A3B8` | "Other", comparisons, ranges |

- **Semantic text colors:** Emerald/Rose 700 in light mode and 400 in dark mode for income/expense amounts ([`docs/DESIGN.md`](docs/DESIGN.md)).
- **Built-in & plugin themes:** [`BUILT_IN_THEMES`](frontend/src/lib/themes.ts) (`securo` default, `ocean`, `forest`, `sunset`, `graphite`, `midnight`, `terminal`, `nebula`, `high-contrast`) and plugin themes only override allowed `#RRGGBB` tokens in `THEME_TOKENS`, optional `radius` (`0..1` rem), and `font` (`sans` | `mono` | `serif`). Instance admins may override `--primary` via `AccentColors`, which derives `--accent` and `--accent-foreground` with `color-mix(in srgb, ...)`.
- **Dark/light handling:** Class-based via `@custom-variant dark (&:is(.dark *));` in [`frontend/src/index.css`](frontend/src/index.css) driven by `next-themes` (`ThemeProvider` in [`frontend/src/components/theme-provider.tsx`](frontend/src/components/theme-provider.tsx)).

### Typography, Radii, Spacing & Shadows

| Category | Value / Convention | Source |
|---|---|---|
| **Font family (sans)** | `'Geist', 'Inter', system-ui, -apple-system, sans-serif` (Google Fonts `Geist:400..800`) | [`frontend/src/index.css`](frontend/src/index.css#L1-L169) |
| **Font features** | `"cv02","cv03","cv04","cv11"`, antialiased | [`frontend/src/index.css`](frontend/src/index.css#L166-L168) |
| **Theme font stacks** | `mono` (system monospace), `serif` (system serif); no extra webfont downloads | [`frontend/src/lib/themes.ts`](frontend/src/lib/themes.ts#L45-L48) |
| **Headings** | `h1, h2, h3 { letter-spacing: -0.035em; }`; page `h1` is `text-2xl font-semibold tracking-tight` | [`frontend/src/index.css`](frontend/src/index.css#L170-L172), [`page-header.tsx`](frontend/src/components/page-header.tsx#L15) |
| **Numeric alignment** | `tabular-nums` on KPIs, balances, and amounts; `ltrAmount()` keeps currency signs/minus signs ordered in RTL | [`ReportView.tsx`](frontend/src/components/reports/ReportView.tsx#L82-L119) |
| **Base radius** | `--radius: 0.625rem` (10px); derived `--radius-sm` (`-4px`), `md` (`-2px`), `lg` (`0.625rem`), `xl` (`+4px`)..`4xl` (`+16px`) | [`frontend/src/index.css`](frontend/src/index.css#L28-L96) |
| **Component radii** | Cards: `rounded-xl`; Buttons/Inputs: `rounded-lg`; Tooltips/Popovers: `0.75rem` | [`card.tsx`](frontend/src/components/ui/card.tsx), [`button.tsx`](frontend/src/components/ui/button.tsx), [`docs/DESIGN.md`](docs/DESIGN.md) |
| **Shadows** | Subtle elevation: `shadow-[0_1px_2px_0_rgba(0,0,0,0.03)]` on `Card`, `shadow-xs` on outline buttons, `shadow-sm` on report cards | [`card.tsx`](frontend/src/components/ui/card.tsx#L10), [`button.tsx`](frontend/src/components/ui/button.tsx#L16) |
| **Spacing** | 4px Tailwind scale; `CardHeader`/`CardContent`/`CardFooter` use `px-6`, `PageHeader` uses `mb-6` | [`card.tsx`](frontend/src/components/ui/card.tsx), [`page-header.tsx`](frontend/src/components/page-header.tsx) |

---

## 3. Layout & Navigation Patterns

- **App shell** ([`frontend/src/components/app-layout.tsx`](frontend/src/components/app-layout.tsx)):
  - **Sidebar:** Collapsible on desktop (`useSidebarState`), drawer on mobile (`sidebarOpen`), holds `ShellLogo` + brand link to `/` (Dashboard has no separate nav item), `WorkspaceSwitcher`, `CollectionSelector`, `visibleNavItems(navItems, hasModule)` grouped by separators (`nav.groupAccounts`, `nav.groupAnalysis`, `nav.groupSetup`), expandable live accounts list, and bottom user/settings menu.
  - **Top bar / global tools:** Command palette (`Cmd/Ctrl+K` via [`command-palette.tsx`](frontend/src/components/command-palette.tsx)), `NotificationBell`, Quick Add Transaction (`+`), AI Assistant toggle (`AgentButton` + [`global-chat-panel.tsx`](frontend/src/components/global-chat-panel.tsx)), and status banners (`ConnectionLost`, `UpdateAvailableBanner`, `AccountClosingNotice`, `QuotaExcessBanner`, `WorkspaceSuspendedNotice`).
- **Page header** ([`frontend/src/components/page-header.tsx`](frontend/src/components/page-header.tsx)):
  - Standardized `PageHeader({ section, title, action })`: uppercase/muted section eyebrow (`text-xs font-medium text-muted-foreground`), `h1` title (`text-2xl font-semibold tracking-tight`), and optional right-aligned primary action.
- **Cards** ([`frontend/src/components/ui/card.tsx`](frontend/src/components/ui/card.tsx)):
  - Compound structure: `Card`, `CardHeader`, `CardTitle`, `CardDescription`, `CardAction`, `CardContent`, `CardFooter` with `data-slot` attributes. Report blocks inside dashboard widgets drop their own card frame (`Flat` context).
- **Tables** ([`frontend/src/components/ui/table.tsx`](frontend/src/components/ui/table.tsx)):
  - `Table` wraps in `overflow-x-auto`; `TableHead` uses `text-start` (RTL-safe); `TableRow` uses `hover:bg-muted/40 data-[state=selected]:bg-muted`. Numeric columns right-align (`text-end` / `tabular-nums`).
- **Dialogs & confirmation** ([`frontend/src/components/ui/dialog.tsx`](frontend/src/components/ui/dialog.tsx), [`delete-confirmation-dialog.tsx`](frontend/src/components/delete-confirmation-dialog.tsx)):
  - Radix `Dialog`; destructive actions always use `DeleteConfirmationDialog` (blocks close while `isPending`, `variant="outline"` Cancel + `variant="destructive"` Confirm).
  - Scrollbar gutter stability: `html { scrollbar-gutter: stable; }` and `body[data-scroll-locked] { margin-right: 0 !important; }` prevent horizontal page shift when dialogs open ([`docs/DESIGN.md`](docs/DESIGN.md)).
- **Forms:**
  - `react-hook-form` + `zod` (`@hookform/resolvers`) + [`frontend/src/components/ui/form.tsx`](frontend/src/components/ui/form.tsx).
  - Use shared `Select`, `CurrencySelect`, `CategoryPicker`, `PayeeSelect`, `DatePickerInput` (with `clearable` for optional dates), `MonthPicker`, and `Switch` — never native `<select>` or native `title` attributes.
- **Loading, empty, and error states:**
  - **Route/page loading:** `PageLoading` spinner (`animate-spin rounded-full h-8 w-8 border-b-2 border-primary`) inside `<Suspense>`; sidebar uses `NavSkeleton` (`animate-pulse`) while workspace modules load; inline data uses `Skeleton` ([`skeleton.tsx`](frontend/src/components/ui/skeleton.tsx)).
  - **Empty states:** Inline centered muted copy (`text-sm text-muted-foreground`, e.g. `t('reports.noData')` or `t('accessTokens.empty')`) with contextual action CTA where applicable (no single global `EmptyState` wrapper component).
  - **Error states:** Mutation failures surface via `sonner` toasts (`toast.error(...)`) translated through [`lib/api-errors.ts`](frontend/src/lib/api-errors.ts) and [`lib/api-error-translations.ts`](frontend/src/lib/api-error-translations.ts); network loss shows [`ConnectionLost`](frontend/src/components/connection-lost.tsx).

---

## 4. Component Conventions

- **UI kit:** **shadcn/ui** (`new-york` style, TypeScript, CSS variables, `lucide-react` icons, unified `radix-ui` package) configured in [`frontend/components.json`](frontend/components.json).
- **Installed primitives** (`frontend/src/components/ui/`): `avatar`, `badge`, `button`, `calendar`, `card`, `command`, `context-menu`, `date-picker-input`, `date-range-picker`, `dialog`, `dropdown-menu`, `form`, `input`, `label`, `monthpicker`, `popover`, `select`, `separator`, `skeleton`, `sonner`, `switch`, `table`, `tabs`, `tooltip` (including `Hint`).
- **Shared domain components:** Live flat under `frontend/src/components/` (e.g., `page-header.tsx`, `currency-select.tsx`, `category-picker.tsx`, `payee-select.tsx`, `delete-confirmation-dialog.tsx`), with feature sub-folders only for multi-part domains (`agents/`, `goals/`, `reports/`).
- **How to add a component:**
  1. Prefer composing existing primitives from `@/components/ui/`. Add new shadcn primitives to `frontend/src/components/ui/` (check `frontend/.npmrc` 7-day npm cooldown if adding dependencies).
  2. Use `@/` path aliases (`@/components/...`, `@/lib/...`, `@/hooks/...`), except files imported by `tsconfig.node.json` / `vitest` node config (see [`nav-items.ts`](frontend/src/lib/nav-items.ts#L16-L18)).
  3. Wrap icon-only or abbreviated controls in `<Hint label={t('...')}>` AND give icon buttons an `aria-label` (enforced by `jsx-a11y/control-has-associated-label` in [`eslint.config.js`](frontend/eslint.config.js)).
  4. Co-locate unit tests (`my-component.test.tsx`) and verify [`components.contract.test.ts`](frontend/src/components/components.contract.test.ts) still imports cleanly.

---

## 5. Charts (Recharts)

Used in [`ReportView.tsx`](frontend/src/components/reports/ReportView.tsx), [`CashflowSankey.tsx`](frontend/src/components/reports/CashflowSankey.tsx), [`portfolio-performance.tsx`](frontend/src/components/portfolio-performance.tsx), [`GoalVisualization.tsx`](frontend/src/components/goals/GoalVisualization.tsx), [`agent-chart.tsx`](frontend/src/components/agents/agent-chart.tsx), and pages (`dashboard.tsx`, `reports.tsx`, `account-detail.tsx`, `assets.tsx`, `group-detail.tsx`).

- **Palette:** 12 ordered theme variables `var(--chart-1)` … `var(--chart-12)`, plus semantic `var(--chart-income, #10B981)`, `var(--chart-expense, #F43F5E)`, and `var(--chart-muted, #94A3B8)`.
- **Axes & tooltips:** `fontSize: 11` on axes; compact currency/number labels on Y-axis (`formatCompactCurrency` / `formatYAxis`), full precision + `usePrivacyMode().mask()` in tooltips.
- **Tooltip surface:** `backgroundColor: 'var(--popover)'`, `color: 'var(--popover-foreground)'`, `border: '1px solid var(--border)'`, `borderRadius: 8` (or `6` in `agent-chart.tsx`), `fontSize: 12`.
- **Focus & layout:** `.recharts-wrapper` focus outlines are suppressed in [`index.css`](frontend/src/index.css#L206-L213); self-measuring charts reserve minimum height before first paint to prevent scroll jumps ([`docs/DESIGN.md`](docs/DESIGN.md)).
- **Entry animations:** Keep Recharts entry animations enabled; use `startTransition` on heavy tab switches so controls respond in the next frame.

---

## 6. Naming & Nomenclature

| Layer | Convention | Examples | Source |
|---|---|---|---|
| **Frontend files & folders** | `kebab-case.tsx` / `kebab-case.ts` (exception: `App.tsx`, `reports/ReportView.tsx`, `goals/GoalVisualization.tsx`, `reports/CashflowSankey.tsx`) | `page-header.tsx`, `use-display-locale.ts`, `account-detail.tsx` | `frontend/src/` |
| **React components** | `PascalCase` named exports (pages default-exported for `lazy()`) | `export function PageHeader`, `export function DeleteConfirmationDialog` | `frontend/src/components/` |
| **React hooks** | `use-<name>.ts` exporting `use<Name>` | `use-app-theme.ts` → `useAppTheme`, `use-privacy-mode.ts` | `frontend/src/hooks/` |
| **API routes** | `/api/<kebab-or-plural-resource>` (`APIRouter(prefix="/api/...")`) | `/api/accounts`, `/api/recurring-transactions`, `/api/document-ai` | `backend/app/api/` |
| **Backend modules** | Closed `ModuleId` enum in `snake_case` | `transactions`, `split_groups`, `invoices` | [`module_service.py`](backend/app/services/module_service.py#L49-L65) |
| **Backend services** | `<domain>_service.py` (helpers may omit `_service`) | `account_service.py`, `card_bill_status_service.py`, `loan_schedule.py` | `backend/app/services/` |
| **Backend models & schemas** | Singular `snake_case.py`, `PascalCase` classes; schemas use `<Model>Create`, `<Model>Update`, `<Model>Read` | `models/account.py` (`Account`), `schemas/account.py` (`AccountRead`) | `backend/app/models/`, `schemas/` |
| **DB tables & columns** | Plural `snake_case` tables (exceptions: `admin_access_log`, `payee_mapping`); `snake_case` UUID PKs (`id`), `workspace_id`, `created_at` | `accounts`, `account_reserved_balances`, `recurring_transactions` | `backend/app/models/` |
| **Migrations** | `NNN_<snake_case_description>.py` sequential integers | `169_category_is_income.py`, `171_loan_readjustments.py` | `backend/alembic/versions/` |
| **Env vars** | `UPPER_SNAKE_CASE` mapped to `snake_case` fields in `Settings` | `MANAGED_INSTANCE`, `PLUGGY_WEBHOOK_SECRET`, `AGENTS_ENABLED` | [`config.py`](backend/app/core/config.py), [`.env.example`](.env.example) |
| **i18n keys** | `camelCase` nested JSON objects (`<domain>.<key>`) | `workspace.settingsTitle`, `accessTokens.copyNow`, `nav.groupAccounts` | [`en.json`](frontend/src/locales/en.json) |
| **Git branches & commits** | `feature/<slug>`, `fix/<slug>`, `design/md`; Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`, `chore:`) | `feat: add CSV export for transactions`, `docs: add DESIGN.md` | [`CONTRIBUTING.md`](CONTRIBUTING.md), `AGENTS.md` |

---

## 7. Architecture Culture

- **Backend layering** (ADR 0011):
  - **Routers** (`backend/app/api/`): Parse requests, enforce auth + `current_workspace` / `current_writable_workspace` + `require_module` / `require_module_write`, delegate to services, return Pydantic schemas.
  - **Services** (`backend/app/services/`): Own all business logic, DB queries (always scoped by `ctx.workspace.id` / `in_bound_workspace`), exact `Decimal` math (`Numeric(15, 2)`), and `app_today()` clock usage (ADR 0002, 0008, 0009).
  - **Models** (`backend/app/models/`): SQLAlchemy 2.0 async `Mapped[...]` models on `Base`.
- **Background jobs** ([`backend/app/worker.py`](backend/app/worker.py), ADR 0007):
  - Celery on Redis (`app/tasks/*_tasks.py`). Tasks are idempotent (safe to re-run hourly/twice-daily) and optional beat entries are gated by config/flags (e.g., `PLUGINS_ENABLED`, external notification channels).
- **Feature flags & modules** ([`module_service.py`](backend/app/services/module_service.py), [`feature_flags.py`](backend/app/core/feature_flags.py), ADR 0004 & 0005):
  - **Optional features:** Single env switch, off by default, zero routes/containers/jobs loaded when off.
  - **Workspace modules:** Resolved server-side via 5-layer chain (Deployment veto → Catalog defaults → Kind policy → Workspace/Account limit → Supplemental) and exposed as `workspace.enabled_modules`.
- **Plugins & integrations** ([`backend/app/plugins/`](backend/app/plugins/), [`backend/app/providers/`](backend/app/providers/), ADR 0015 & 0023):
  - Built-in bank/FX/market providers implement `providers/base.py`. External plugins run in a sandboxed `plugin_runner/`, declare manifests (`manifest.py`), and plug into `PluginPayloadProvider` (`plugins/provider.py`) or themes (`pluginTheme` in `themes.ts`).
- **Testing approach:**
  - **Backend:** `pytest` on in-memory SQLite (`Base.metadata.create_all`) with `*_postgres.py` tests against `POSTGRES_TEST_URL`. Includes contract sweep (`tests/api_contract/`), workspace boundary (`test_workspace_boundary_schema.py`), write-gate coverage (`test_write_permission_coverage.py`), and migration chain/drift checks. CI enforces `>= 60%` coverage.
  - **Frontend:** `vitest` (`node` project for `src/lib/*.test.ts`, `jsdom` for UI) using `renderWithProviders` (`@/test/utils`), `vi.mock('@/lib/api', ...)`, i18n parity check (`src/locales/i18n.test.ts`), and import contract tests (`pages.contract.test.ts`, `components.contract.test.ts`).

---

## 8. Accessibility & Responsive Rules

From [`docs/DESIGN.md`](docs/DESIGN.md), [`frontend/eslint.config.js`](frontend/eslint.config.js), and [`frontend/src/index.css`](frontend/src/index.css):

- **WCAG Contrast:** Non-text controls (borders, switch tracks, checkboxes, selected segments) require **3:1**; body text requires **4.5:1** in both light and dark modes (verified in [`themes.ts`](frontend/src/lib/themes.ts) via `contrastRatio()`). Outlined controls keep `--input` / `--border` rather than darkening to `--muted-foreground`.
- **Labels & Hints:** `eslint-plugin-jsx-a11y` enforces `control-has-associated-label` on `Button` and `anchor-has-content` on `Link`. Icon-only buttons require `aria-label` plus `<Hint label={...}>`.
- **Keyboard & Focus:** Radix keyboard navigation (arrows, type-ahead, Enter/Space, Escape) must be preserved; closing a menu restores focus to its trigger; focusing a dialog close button or calendar stepper does not auto-open its tooltip.
- **RTL Support:** Use logical CSS (`text-start`, `me-1`, `pe-0`) and automatic `.rtl-mirror` / Lucide directional icon flipping under `[dir='rtl']`.
- **Responsive & Touch:** Mobile drawer sidebar, responsive `PageHeader` (`flex-col sm:flex-row`), container queries (`@lg:`, `@2xl:`) in `ReportView`, and visible text labels on touch devices where hover hints do not appear. `prefers-reduced-motion: reduce` disables ambient animations.

---

## 9. How to Add a Feature & Do / Don't

### Checklist: Adding a New CashBuffer Module

1. **ADR:** If introducing/changing an architectural rule, add an ADR in `docs/adr/`.
2. **Backend Model & Migration:** Add SQLAlchemy model with `workspace_id` (and `Numeric(15, 2)` for money) in `backend/app/models/`, export in `models/__init__.py`, create sequential migration `NNN_*.py`, and run `python3 scripts/check_migration_chain.py`.
3. **Module Registration:** Add enum member to `ModuleId` and `CATALOG` in `backend/app/services/module_service.py` (and `MODULE_IDS` in `frontend/src/lib/modules.ts`).
4. **Service & Router:** Put business logic in `backend/app/services/<feature>_service.py` using `app_today()` and `Decimal`. Add router in `backend/app/api/<feature>.py` with `require_module` / `require_module_write` (which enforces `current_writable_workspace`), wire in `app/main.py`, and map scopes in `app/core/access_token_scopes.py` if token-accessible.
5. **Frontend Page & Nav:** Add API methods in `frontend/src/lib/api.ts` + types in `frontend/src/types/index.ts`, add lazy route in `App.tsx` wrapped in `<ModuleRoute module="...">`, and add entry in `frontend/src/lib/nav-items.ts`.
6. **UI & i18n:** Follow [`docs/DESIGN.md`](docs/DESIGN.md) (`PageHeader`, shared `ui/` kit, `Hint`, dark/light contrast), add all keys to `frontend/src/locales/en.json` and every other locale file.
7. **Tests & Map:** Add backend pytest tests + frontend Vitest tests (`renderWithProviders`), update `AGENTS.md` map if paths changed, and run `ruff check .`, `ty check .`, `pytest`, `npm run lint`, `npm run build`, and `npm test`.

### Do / Don't

| Do | Don't |
|---|---|
| Use `Decimal` + `Numeric(15, 2)` for all money | Never use `float` for amounts or balances |
| Use `app_today()` / `today_in()` for dates | Never call `date.today()` in services |
| Filter every query by `ctx.workspace.id` | Never omit `workspace_id` or rely on `workspace_autostamp` |
| Gate every mutating route with `current_writable_workspace` | Never add a mutating route without write-gate or allowlist entry |
| Use `Hint` (`tooltip.tsx`) + `aria-label` on icon controls | Never use native HTML `title="..."` or `cursor-help` |
| Use shared `Select`, `DropdownMenu`, `CurrencySelect`, `DatePickerInput` | Never add native `<select>` or custom unsearchable dropdowns |
| Update all locale JSONs when adding UI copy | Never leave untranslated strings or mismatched placeholders |

---

## 10. Domain Glossary

| Term | Meaning in CashBuffer | Exact Code Names (Backend / DB / Frontend) |
|---|---|---|
| **Workspace** | Tenant & data isolation boundary (`personal` or `business`) | `Workspace` (`workspaces`), `WorkspaceContext`, `WorkspaceSwitcher` |
| **Account** | Checking, savings, credit card, or loan account | `Account` (`accounts`), `AccountCard` (`account_cards`), `accounts.tsx`, `account-detail.tsx` |
| **Reserved Balance** | Bank-held funds inside a connected account (e.g. *cofrinhos*); shown separately, never added to totals | `AccountReservedBalance` (`account_reserved_balances`), `reserved_balances` |
| **Transaction** | Income, expense, transfer, or adjustment entry | `Transaction` (`transactions`), `TransactionCategoryLine`, `TransactionSplit`, `transactions.tsx` |
| **Category** | Hierarchical income/expense classification (supports `is_income` flag) | `Category` (`categories`), `CategoryGroup` (`category_groups`), `CategoryPicker` |
| **Payee** | Merchant or counterparty normalized across transactions | `Payee` (`payees`), `PayeeMapping` (`payee_mapping`), `PayeeSelect`, `payees.tsx` |
| **Rule** | Condition → action automation for categorizing/tagging transactions | `Rule` (`rules`), `rule_engine.py`, `rule_packs.py`, `rules.tsx` |
| **Recurring** | Scheduled or bank-detected repeating transaction template | `RecurringTransaction` (`recurring_transactions`), `RecurringDetectionState`, `recurring.tsx` |
| **Budget** | Periodic spending target per category | `Budget` (`budgets`), `budget_service.py`, `budgets.tsx` |
| **Goal** | Savings or debt-payoff target with progress projection | `Goal` (`goals`), `goal_service.py`, `GoalVisualization.tsx`, `goals.tsx` |
| **Group (Split Group)** | Shared-expense group among members with balances & settlements | `Group` (`groups`), `GroupMember` (`group_members`), `GroupSettlement` (`group_settlements`), `groups.tsx` |
| **Asset** | Investment holding, property, or vehicle with valuation history | `Asset` (`assets`), `AssetValue` (`asset_values`), `AssetTransaction` (`asset_transactions`), `assets.tsx` |
| **Collection** | Saved subset of accounts used to filter shell/views | `Collection` (`collections`), `useCollectionFilter`, `CollectionSelector` |
| **Reimbursement** | Allocation linking an incoming refund/repayment to an expense | `ReimbursementAllocation` (`reimbursement_allocations`), `reimbursement_netting.py` |
| **Invoice** | Business billing document, schedules, and line items | `Invoice` (`invoices`), `InvoiceLine`, `InvoiceSchedule`, `invoices.tsx` |

---

## 11. Open Questions & Inconsistencies Observed

1. **Securo identifiers in internal tokens/keys:** While user-facing branding is CashBuffer, several internal identifiers still carry `securo` — e.g., `DEFAULT_THEME_ID = 'securo'` and `SECURO_COLORS` in [`themes.ts`](frontend/src/lib/themes.ts#L64-L295), CSS keyframes `.securo-highlight-flash` / `.securo-aurora` in [`index.css`](frontend/src/index.css#L215-L288), `securo-chart` fenced blocks in [`agent-chart.tsx`](frontend/src/components/agents/agent-chart.tsx#L21), `USER_EDITED_KEY = "securo_user_edited"` in [`transaction.py`](backend/app/models/transaction.py#L28-L35), Celery app name `"securo"` in [`worker.py`](backend/app/worker.py#L10), and default `database_url` in [`config.py`](backend/app/core/config.py#L119). **Decision needed:** keep as legacy/compatibility keys or rename in a dedicated migration?
2. **Chart tooltip border-radius:** [`ReportView.tsx`](frontend/src/components/reports/ReportView.tsx#L41) uses `borderRadius: 8`, whereas [`agent-chart.tsx`](frontend/src/components/agents/agent-chart.tsx#L77) uses `borderRadius: 6` and [`docs/DESIGN.md`](docs/DESIGN.md#L11) specifies `0.75rem` (12px) for tooltips.
3. **Table naming exceptions:** Most SQLAlchemy tables use plural `snake_case`, except `admin_access_log`, `admin_access_log_viewer`, and `payee_mapping` (singular). New tables should stick to plural `snake_case`.
4. **Component filename casing:** Almost all frontend files are `kebab-case.tsx`, with three PascalCase exceptions (`ReportView.tsx`, `CashflowSankey.tsx`, `GoalVisualization.tsx`). New files should use `kebab-case.tsx`.
5. **Two `DESIGN.md` files:** [`docs/DESIGN.md`](docs/DESIGN.md) covers frontend interaction/UI conventions (referenced by ADR 0075 and `AGENTS.md`), while root [`DESIGN.md`](DESIGN.md) covers the full-stack design system & engineering conventions. Keep them cross-linked or decide whether to merge `docs/DESIGN.md` into root `DESIGN.md` in a future PR.
