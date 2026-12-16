<h1 align="center">CashBuffer</h1>
<p align="center">
  <a href="https://www.gnu.org/licenses/agpl-3.0"><img src="https://img.shields.io/badge/License-AGPL--3.0-blue.svg" alt="License: AGPL-3.0" /></a>
</p>

<h3 align="center">Your money in order, your mind at peace.</h3>

<p align="center">
CashBuffer is an open-source finance manager for your personal life and your small business. Your banks, cards, investments and budgets come together in one place, your transactions are categorized and you see where your money is going. It runs on your own server, so your data stays yours.
</p>

## Attribution

CashBuffer is based on [Securo](https://github.com/securo-finance/securo), licensed AGPL-3.0; modifications are released under AGPL-3.0. Files in this repository were modified from the upstream Securo codebase. See [NOTICE.md](NOTICE.md) and [LICENSE](LICENSE).

## Quick Start

```bash
git clone https://github.com/Naseeb-Nex/CashBuffer.git && cd CashBuffer
docker compose up --build
```

Open [http://localhost:3000](http://localhost:3000) and create an account.

## Features

- Multi-account management with running balances
- Transaction management with search, filters, and CSV export
- File import (OFX, QIF, CAMT, CSV)
- Auto-categorization rules engine
- Recurring transactions, budgets, and loan/financing tracking
- Goals and savings targets with progress tracking
- Asset management with valuation tracking and growth rules
- Portfolio performance and market benchmarks
- Reports: Net Worth and Income vs Expenses with category sparklines
- In-app notifications
- Multi-currency support with automatic FX conversion
- Multi-user support with workspaces, roles, and an admin panel
- Passkeys, two-factor authentication (TOTP), and OIDC single sign-on
- Bank sync via providers (Enable Banking, SimpleFIN, Pluggy, extensible)
- AI Agents (optional): self-hosted LLM chat with tool-use over your data

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for setup and guidelines.

## License

This project is licensed under the [GNU Affero General Public License v3.0](LICENSE).

This means you can freely use, modify, and distribute this software, but any modifications — including when used as a network service (SaaS) — must also be released under the AGPL-3.0.
