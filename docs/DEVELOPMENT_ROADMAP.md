# Development Roadmap — NEXORA

| Field | Value |
| --- | --- |
| **Document Status** | Draft v1.0 — Task 001 Foundation |
| **Planning Approach** | Milestone-based, accuracy-first, incremental delivery |

---

## Phase Overview

```mermaid
flowchart LR
    P0["Phase 0\nFoundation\n(Current)"] --> P1["Phase 1\nScaffolding &\nAuth Base"]
    P1 --> P2["Phase 2\nData Model &\nRatio Engine"]
    P2 --> P3["Phase 3\nStock Intel\nAPI & UI"]
    P3 --> P4["Phase 4\nAI Research\nStudio"]
    P4 --> P5["Phase 5\nWatchlists &\nThesis Tracker"]
    P5 --> P6["Phase 6\nCompliance,\nBeta & Launch"]
```

---

## Phase 0 — Foundation & Architecture *(Task 001 — Current)*
- **Objective:** Establish clean repository structure, documentation, licensing strategy, security baseline, and database blueprint without writing premature app code.
- **Deliverables:**
  - Base folder hierarchy (`apps/web`, `apps/api`, `docs`, `infrastructure`, `scripts`).
  - `.gitignore`, `.env.example`, `LICENSE` (draft proprietary), `README.md`.
  - `PRD.md`, `ARCHITECTURE.md`, `DATA_STRATEGY.md`, `DATABASE_DESIGN.md`, `SECURITY.md`, `DEVELOPMENT_ROADMAP.md`.
- **Exit Gate:** Founder review and explicit approval of Task 001.

---

## Phase 1 — Engineering Scaffolding & Auth Foundation *(Task 002+)*
- **Objective:** Runnable local dev environment with minimal dependencies, DB migrations, automated testing harness, and secure user auth.
- **Deliverables:**
  - Docker Compose setup in `infrastructure/` for PostgreSQL (`pgvector`) and Redis.
  - FastAPI skeleton (`apps/api/`) with `/health`, config validation, structured logging, Alembic setup, and pytest suite.
  - Next.js skeleton (`apps/web/`) with Tailwind CSS design tokens matching the dark charcoal / warm amber terminal aesthetic.
  - Auth module: registration, login, token refresh, logout, Argon2id hashing, account deletion endpoint, and cross-user isolation tests.
  - Basic CI workflow (linting, type checks, unit/integration tests).
- **Exit Gate:** Clean local startup from `README.md`, green CI tests, zero secrets committed.

---

## Phase 2 — Financial Universe & Deterministic Engine
- **Objective:** Implement core equity schema and rock-solid, tested financial calculation engine for 20–50 companies.
- **Deliverables:**
  - Alembic migrations for `companies`, `stock_symbols`, `financial_statements`, `quarterly_results`, `financial_ratios`, `shareholding`, `announcements`, `research_sources`, `price_history`.
  - Pure Python `modules/engine/` computing growth rates, margins, ROE, ROCE, cash flow conversion, leverage ratios, and valuation ratios using `Decimal`.
  - Ingestion & validation pipeline adapter supporting official disclosures (with strict `NULL` handling, unit normalization, standalone vs. consolidated tagging, and revision tracking).
  - Unit tests covering normal cases, losses/negative equity, missing inputs, and corporate action adjustments.
- **Exit Gate:** 100% deterministic test coverage on financial ratio engine; initial batch of verified company fixtures loaded cleanly.

---

## Phase 3 — Stock Intelligence API & Terminal UI
- **Objective:** Deliver the core fundamental research workflow end to end.
- **Deliverables:**
  - API endpoints for company search, profiles, annual/quarterly statements, ratios, shareholding, peer comparison, and basic EOD price history.
  - Terminal-inspired responsive frontend: search bar, company overview header, statement tables (standalone/consolidated toggle), provenance tooltips (period, source, timestamp, lineage), peer comparison table, and initial Recharts price/financial charts.
  - Explicit handling of missing values (`"N/A"`, never `0`).
- **Exit Gate:** Users can search, inspect, and compare 20–50 companies with visible provenance and zero fake data.

---

## Phase 4 — AI Research Studio (Evidence-Backed RAG)
- **Objective:** Build the decoupled 6-stage AI research pipeline with strict citation verification.
- **Deliverables:**
  - `document_chunks` migration with `pgvector` and document ingestion/chunking pipeline.
  - Provider-neutral `LLMProvider` adapter (plus deterministic `mock` adapter for CI tests).
  - Structured report generation separating `verified_fact`, `calculated_metric`, `management_commentary`, `analyst_interpretation`, and `estimate_scenario` (bull/base/bear).
  - Deterministic citation & numeric verification layer that rejects or flags fabricated references.
  - `research_reports` persistence, Research History UI, and inline citation drawer.
  - Financial Q&A scoped strictly to retrieved evidence and verified metrics.
- **Exit Gate:** Automated tests confirm fabricated source IDs and mismatched figures are caught; all generated reports store prompt/model version and audit metadata.

---

## Phase 5 — Watchlists & Investment Thesis Tracker
- **Objective:** Enable disciplined investor workflows and retention features.
- **Deliverables:**
  - User-isolated Watchlists CRUD (`watchlists`, `watchlist_items`).
  - Investment Thesis Tracker CRUD (`investment_theses`) capturing rationale, assumptions, risks, and catalysts.
  - Scheduled 30-, 60-, and 90-day review checkpoints (`thesis_reviews`) with side-by-side comparison of original assumptions vs. subsequent results.
  - Strict cross-user authorization tests on all personal data endpoints.
- **Exit Gate:** End-to-end user journey complete from company discovery → AI research → watchlist → thesis → 30/60/90-day review.

---

## Phase 6 — Compliance, Licensed Data & Private Beta
- **Objective:** Prepare NEXORA for real external users and commercial viability.
- **Deliverables:**
  - Formal legal reviews: brand trademark/domain check, commercial data vendor licensing agreement, DPDP Act 2023 privacy policy, SEBI RA/IA regulatory boundary review.
  - Swap/activate licensed EOD + fundamental data vendor through `providers/data/`.
  - Security review (dependency scan, secrets scan, rate-limit tuning, backup/restore drill).
  - Onboarding of initial private beta cohort with feedback loops and error monitoring.
- **Exit Gate:** Signed-off compliance checklist and stable private beta operations.

---

## Post-MVP Backlog (Deferred Until After Beta Validation)
- **Portfolio Intelligence (Module E):** Manual holdings, transaction ledger for realized P&L, sector exposure, concentration analytics.
- **Advanced Technical Intelligence (Module D):** Candlesticks, RSI, MACD, SMA/EMA, volatility, support/resistance.
- **News Intelligence (Module G):** Licensed news API integration, categorization, sentiment scoring.
- **Stock Screener (Module H):** Multi-factor fundamental filters and saved screens.
- **Market Overview (Module A):** Nifty 50 / Sensex breadth, sectors, gainers/losers.
- **Universe Expansion:** Scaling from 50 companies to Nifty 500 and broader NSE/BSE listings.
