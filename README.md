# NEXORA — Intelligence for Better Investing

> **Understand every stock. Before you invest.**

NEXORA is an AI-powered Indian stock research and investment intelligence platform focused on **NSE** and **BSE** listed equities. It is being built as a commercially viable fintech SaaS product that helps beginner investors, retail investors, and experienced market participants analyze companies with verified financial data, deterministic calculations, and evidence-backed AI research.

> **Status:** Task 001 — Project Foundation & Engineering Setup complete. Application code, dependencies, and external integrations have not been implemented yet.  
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

## Local Development Plans

### Prerequisites (for upcoming implementation tasks)

- **Git** (2.40+)
- **Node.js** (20 LTS or newer) and a JS package manager (`pnpm` or `npm`)
- **Python** (3.11 or 3.12+)
- **Docker & Docker Compose** (for local PostgreSQL with `pgvector` and Redis)

### Planned Setup Workflow (Task 002+)

Once application scaffolding is approved and added:

1. Copy `.env.example` to `.env` and populate local-only values.
2. Start PostgreSQL (`pgvector`) and Redis via Docker Compose from `infrastructure/`.
3. Run Alembic database migrations inside `apps/api/`.
4. Start the FastAPI server (`apps/api/`) and Next.js dev server (`apps/web/`).
5. Run automated tests for deterministic financial calculations, API endpoints, and frontend components.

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
