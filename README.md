# NEXORA — Intelligence for Better Investing

> **Understand every stock. Before you invest.**

NEXORA is an AI-powered Indian stock research and investment intelligence platform focused on **NSE** and **BSE** listed equities. It is being built as a commercially viable fintech SaaS product that helps beginner investors, retail investors, and experienced market participants analyze companies with verified financial data, deterministic calculations, and evidence-backed AI research.

> **Status:** Task 002B — Backend, Infrastructure & Frontend Foundation complete (FastAPI skeleton, SQLAlchemy 2.x/Alembic, PostgreSQL 16 + `pgvector` and Redis Docker Compose, and Next.js App Router frontend shell). No financial models, real market data, authentication, or AI integrations have been implemented yet.
> **Brand Notice:** *NEXORA* is a working brand name. Trademark and domain availability have not been verified.  
> **Regulatory Notice:** NEXORA does not currently provide personalized investment advice or SEBI-regulated buy/sell recommendations. Formal Indian securities-law review is required before launching any advisory or research-analyst-regulated features.

---

## Product Overview

NEXORA unifies the core workflows of fundamental equity research for Indian markets:

- **Market Overview** — Nifty 50, Sensex, market breadth, sector performance, gainers/losers, and market news.
- **Stock Intelligence** — Company profiles, NSE/BSE identifiers, annual and quarterly statements (standalone and consolidated), growth, profitability, cash flow, balance sheet, shareholding patterns, valuation metrics, and peer comparison.
- **AI Research Studio** — Evidence-backed company research, fundamental explanations, bull/base/bear scenarios, risk identification, financial Q&A, source citations, and research history.
- **Technical Intelligence** — Candlestick charts, RSI, MACD, moving averages, volume analysis, historical volatility, and support/resistance tools.
- **Portfolio Intelligence** — Manually entered holdings, average purchase price, unrealized/realized P&L, asset allocation, and sector exposure.
- **Investment Thesis Tracker** — Record investment rationale, risks, assumptions, and catalysts; schedule structured 30-, 60-, and 90-day reviews against actual results.
- **News Intelligence** — Company announcements, earnings updates, categorization, sentiment analysis, and source tracking.
- **Stock Screener** — Filter equities by growth, ROE, ROCE, leverage, valuation, and custom criteria.

### Initial MVP Scope

The MVP intentionally limits coverage to **20–50 Indian listed companies** to prioritize data accuracy, auditability, and reliable AI grounding over breadth. Excluded from MVP: brokerage integrations, automated trading, options/F&O analytics, and social trading.

---

## Architecture Principles

1. **Financial Accuracy First** — Never invent financial figures or silently substitute missing values with zero. Every figure tracks its reporting period, publication date, retrieval timestamp, statement scope (standalone vs. consolidated), and data lineage (`reported`, `calculated`, `estimated`, `ai_generated`).
2. **Deterministic Financial Engine** — Python calculation modules compute all ratios, growth rates, and valuation metrics independently. AI never serves as the source of truth for numbers; it explains verified outputs.
3. **Separated AI Pipeline** — Data ingestion, validation, financial calculation, document retrieval (RAG), AI generation, and citation verification are strictly decoupled stages.
4. **Provider-Neutral AI** — LLM and embedding integrations sit behind clean interfaces so providers can be swapped without rewriting research logic.
5. **Licensing & Compliance Awareness** — Public accessibility does not imply commercial redistribution rights. All external market data, filings, and news sources go through licensing review before integration.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/DATA_STRATEGY.md](docs/DATA_STRATEGY.md) for full details.

---

## Technology Stack

| Layer | Planned Technology |
| --- | --- |
| **Frontend** | Next.js, React, Tailwind CSS, Recharts, Lucide Icons |
| **Backend** | Python, FastAPI, Pydantic, SQLAlchemy, Alembic |
| **Database** | PostgreSQL with `pgvector` (for future document/RAG retrieval) |
| **Cache / Jobs** | Redis (future caching and background processing) |
| **AI / RAG** | Provider-neutral LLM API adapter, document chunking/embedding, citation verifier |
| **Infrastructure** | Git & GitHub, Docker, environment-based configuration |

---

## Repository Structure

```text
nexora/
├── apps/
│   ├── web/                 # Next.js frontend application (planned)
│   └── api/                 # FastAPI backend application & financial engine (planned)
├── docs/
│   ├── PRD.md               # Product Requirements Document
│   ├── ARCHITECTURE.md      # System, backend, and AI pipeline architecture
│   ├── DATA_STRATEGY.md     # Data sources, licensing, and fallback strategy
│   ├── DATABASE_DESIGN.md   # Relational schema, entities, and lineage rules
│   ├── SECURITY.md          # Security architecture and regulatory checklist
│   └── DEVELOPMENT_ROADMAP.md # Milestone-based execution plan
├── infrastructure/          # Docker, deployment, and local service configs (planned)
├── scripts/                 # Data ingestion, validation, and maintenance scripts (planned)
├── .env.example             # Safe environment configuration template
├── .gitignore               # Repository ignore rules
├── LICENSE                  # Proprietary license notice (draft)
└── README.md                # Project overview and documentation index
```

---

## Documentation Index

- [PRD.md](docs/PRD.md) — Vision, personas, modules, MVP scope, user journeys, and acceptance criteria.
- [ARCHITECTURE.md](docs/ARCHITECTURE.md) — System architecture, modular backend, data flow, AI research pipeline, and security boundaries.
- [DATA_STRATEGY.md](docs/DATA_STRATEGY.md) — Official disclosures vs. exchange feeds vs. third-party APIs, licensing matrix, and compliance rules.
- [DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) — Core entities, relationships, temporal/revision tracking, and financial data integrity constraints.
- [SECURITY.md](docs/SECURITY.md) — Auth, secrets, API/DB hardening, privacy, logging, and Indian securities-law review checklist.
- [DEVELOPMENT_ROADMAP.md](docs/DEVELOPMENT_ROADMAP.md) — Phased implementation milestones from foundation through commercial readiness.

---

## Local Development Setup (Backend & Infrastructure)

### Prerequisites

- **Git** (2.40+)
- **Python** (3.12+)
- **uv** (Python package and environment manager)
- **Docker Desktop / Docker Engine** with Docker Compose (for PostgreSQL 16 + `pgvector` and Redis)
- **Node.js** (20 LTS or newer, for upcoming frontend tasks)

### 1. Install `uv` (Windows PowerShell)

If `uv` is not already installed:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### 2. Configure Environment Variables

Copy `.env.example` to `.env` at the repository root and update local-only credentials as needed:

```powershell
Copy-Item .env.example .env
```

Never commit `.env` or add real API keys/secrets.

### 3. Start PostgreSQL 16 (`pgvector`) and Redis

From the repository root:

```powershell
docker compose up -d
docker compose ps
```

Ports are bound strictly to `127.0.0.1` (`5432` for PostgreSQL, `6379` for Redis) with named persistent volumes and health checks.

### 4. Install Backend Dependencies

```powershell
Set-Location apps/api
uv sync --all-groups
```

### 5. Run Database Migrations (Alembic)

With PostgreSQL running, apply migrations from `apps/api`:

```powershell
uv run alembic upgrade head
```

The initial migration (`0001_enable_pgvector`) enables the PostgreSQL `vector` extension.

### 6. Start the FastAPI Server

From `apps/api`:

```powershell
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Available foundation endpoints:

- `GET http://127.0.0.1:8000/health` — Application liveness (independent of DB/Redis).
- `GET http://127.0.0.1:8000/api/v1/health` — Versioned liveness endpoint.
- `GET http://127.0.0.1:8000/api/v1/health/ready` — Explicit PostgreSQL and Redis readiness check (`200` when ready, `503` otherwise).
- `GET http://127.0.0.1:8000/docs` — Interactive OpenAPI documentation (enabled in `development`/`test` only).

### 7. Run Tests and Ruff Checks

From `apps/api`:

```powershell
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

---

## Local Development Setup (Frontend)

### Prerequisites

- **Node.js** (20 LTS or newer)
- **pnpm** (package manager)

### 1. Install `pnpm` (Windows PowerShell)

If `pnpm` is not already installed:

```powershell
npm install -g pnpm
```

### 2. Configure Frontend Environment Variables

Copy `apps/web/.env.example` to `apps/web/.env.local` if you need to override the backend API URL:

```powershell
Copy-Item apps/web/.env.example apps/web/.env.local
```

Only public variables prefixed with `NEXT_PUBLIC_` belong in frontend configuration (never secrets or API keys).

### 3. Install Frontend Dependencies

```powershell
Set-Location apps/web
pnpm install
```

### 4. Start the Development Server

From `apps/web`:

```powershell
pnpm dev
```

Open `http://localhost:3000`. The Overview and Settings pages include a live liveness check targeting `NEXT_PUBLIC_API_BASE_URL/health`.

### 5. Lint, Typecheck, and Production Build

From `apps/web`:

```powershell
pnpm lint
pnpm exec tsc --noEmit
pnpm build
```

---

## Roadmap Summary

- **Phase 0 (Current):** Project foundation, architecture, licensing, security, and database design.
- **Phase 1:** Repository scaffolding, Dockerized Postgres/Redis, CI checks, and auth foundation.
- **Phase 2:** Company universe (20–50 stocks), financial statement schema, deterministic ratio engine, and ingestion pipeline for verified filings.
- **Phase 3:** Stock intelligence API & terminal-style UI (search, profile, statements, ratios, peer comparison, basic charts).
- **Phase 4:** AI Research Studio (RAG pipeline, citation verification, risk identification, research history).
- **Phase 5:** Watchlists, Investment Thesis Tracker (30/60/90-day reviews), and basic Portfolio Intelligence.
- **Phase 6:** Regulatory/legal review, licensed market data upgrade, security audit, and private beta launch.

Full milestone breakdown: [docs/DEVELOPMENT_ROADMAP.md](docs/DEVELOPMENT_ROADMAP.md).
