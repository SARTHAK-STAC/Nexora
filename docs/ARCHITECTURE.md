# System Architecture — NEXORA

| Field | Value |
| --- | --- |
| **Document Status** | Draft v1.0 — Task 001 Foundation |
| **Architecture Style** | Modular Monolith Backend + Separated Next.js Frontend |
| **Primary Stack** | Next.js / React / Tailwind CSS + FastAPI / SQLAlchemy / PostgreSQL (`pgvector`) + Redis |

---

## 1. Architectural Philosophy

NEXORA is designed as a **production-minded modular monolith** rather than premature microservices:
- Clear module boundaries inside `apps/api/` make domain logic easy to test, audit, and extract later if scale demands it.
- Strict separation of concerns ensures **financial calculations, data ingestion, and AI research** never blur together.
- Do not overengineer the MVP: one PostgreSQL instance (with `pgvector`), one FastAPI backend, one Next.js frontend, and optional Redis for caching/background jobs is sufficient well beyond the initial 20–50 company universe.

---

## 2. High-Level System Architecture

```mermaid
flowchart TB
    User["User Browser (Desktop / Mobile)"]
    Web["Frontend: apps/web (Next.js + React + Tailwind + Recharts)"]
    API["Backend API: apps/api (FastAPI + Pydantic)"]

    subgraph Modules["Modular Backend Domains"]
        Auth["Auth & Users"]
        Market["Companies & Market Data"]
        FinEngine["Deterministic Financial Engine"]
        Watch["Watchlists & Thesis Tracker"]
        AI["AI Research Studio & Citation Verifier"]
        Ingest["Data Ingestion & Validation Pipelines"]
    end

    PG[("PostgreSQL + pgvector\n(Core Financial Data, Revisions,\nEmbeddings, User State)")]
    Redis[("Redis\n(Cache, Rate Limits,\nBackground Job Queue - future)")]
    ObjStore[("Document Storage\n(Raw Filings / PDFs - local/S3)")]
    LLM["Provider-Neutral LLM Adapter\n(External APIs)"]
    Sources["Licensed Data Feeds &\nOfficial Filings"]

    User -->|HTTPS| Web
    Web -->|REST JSON / Auth Tokens| API
    API --> Auth
    API --> Market
    API --> FinEngine
    API --> Watch
    API --> AI
    Ingest --> Sources
    Ingest --> ObjStore
    Ingest --> PG
    Auth --> PG
    Market --> PG
    FinEngine --> PG
    Watch --> PG
    AI --> PG
    AI --> FinEngine
    AI --> LLM
    API --> Redis
```

---

## 3. Frontend / Backend Separation

- **`apps/web/` (Next.js, React, Tailwind CSS, Recharts, Lucide):**
  - Responsible strictly for presentation, client-side state, routing, responsive layout, charting, and calling the versioned REST API (`/api/v1/...`).
  - Contains **no business logic for financial calculations**, **no database access**, and **no direct LLM API keys**.
  - Communicates only over HTTPS JSON contracts defined by FastAPI/Pydantic OpenAPI schemas.
- **`apps/api/` (Python, FastAPI, Pydantic, SQLAlchemy, Alembic):**
  - Single source of truth for authentication, authorization, data validation, financial ratio computation, ingestion orchestration, RAG retrieval, and AI report verification.
  - Exposes versioned endpoints (`/api/v1/...`) so future web, mobile, or institutional clients can reuse the same backend cleanly.

---

## 4. Planned Modular Backend Layout (`apps/api/`)

*Not created yet — documented here as the blueprint for Task 002+.*

```text
apps/api/
├── alembic/                 # Database migrations
├── app/
│   ├── main.py              # FastAPI entry point & middleware
│   ├── core/                # Config, security, logging, rate limiting, exceptions
│   ├── db/                  # SQLAlchemy session, base models, pgvector setup
│   ├── modules/
│   │   ├── auth/            # Registration, login, token refresh, account deletion
│   │   ├── companies/       # Profiles, symbols, search, shareholding, announcements
│   │   ├── financials/      # Statements, quarterly results, corporate action adjustments
│   │   ├── engine/          # Pure, deterministic Python financial ratio calculations
│   │   ├── market/          # Price history & basic technical indicators (future)
│   │   ├── watchlists/      # User-isolated watchlists
│   │   ├── theses/          # Investment theses & 30/60/90-day reviews
│   │   ├── portfolios/      # Manual holdings & P&L (post-MVP)
│   │   ├── rag/             # Document chunking, embedding, vector retrieval
│   │   └── research/        # AI report orchestration, prompt templates, citation verifier
│   ├── providers/
│   │   ├── llm/             # Provider-neutral LLM & embedding adapter interface
│   │   └── data/            # Plug-in data source adapters (official filings, licensed feeds)
│   └── workers/             # Future background tasks (Redis-backed)
└── tests/
    ├── unit/                # Deterministic financial engine & citation verifier tests
    └── integration/         # API auth, isolation, and DB constraint tests
```

---

## 5. Data Flow & Financial Data Rules

1. **Ingestion (`providers/data/` → `scripts/` / `workers/`):**
   - Pulls raw filings or licensed market datasets with explicit `source_name`, `source_url_or_ref`, `published_at`, and `retrieved_at`.
   - Raw source artifacts are stored immutably before parsing so any figure can be audited back to origin.
2. **Validation:**
   - Schema validation (Pydantic), unit normalization (e.g., INR Crores vs. Lakhs explicitly tracked and normalized), standalone vs. consolidated tagging, and sanity checks (e.g., Assets ≈ Liabilities + Equity tolerance checks, flagging discrepancies rather than altering numbers).
   - Missing fields remain `NULL`; never silently defaulted to `0`.
   - Revisions create a new version record linked to the prior revision rather than overwriting history.
3. **Deterministic Calculation (`modules/engine/`):**
   - Pure Python functions using `Decimal` where monetary precision matters.
   - Outputs are written with `data_lineage = 'calculated'`, formula version identifier (e.g., `ratio_engine_v1`), and references to exact input statement IDs.
   - Edge cases (negative net worth, zero/negative denominators, missing trailing quarters) return `NULL` plus an explicit reason flag (e.g., `negative_denominator`, `insufficient_history`).
4. **API Serving:**
   - API responses return values alongside metadata (`period_end`, `statement_scope`, `currency`, `unit`, `lineage`, `source`, `published_at`, `retrieved_at`) so the frontend can always display provenance accurately.

---

## 6. AI Research Pipeline (Strict Separation of Stages)

To eliminate fabricated numbers and fake citations, the AI Research Studio executes **six distinct stages**:

```mermaid
flowchart LR
    S1["1. Data Ingestion\n(Raw Filings & Data)"] --> S2["2. Data Validation\n(Units, Scope, NULLs)"]
    S2 --> S3["3. Financial Engine\n(Deterministic Ratios)"]
    S3 --> S4["4. Document Retrieval\n(PostgreSQL + pgvector)"]
    S4 --> S5["5. AI Report Generation\n(Provider-Neutral LLM)"]
    S5 --> S6["6. Citation Verification\n(Deterministic Check)"]
```

1. **Data Ingestion:** Collects official filings/licensed records into immutable storage with provenance metadata.
2. **Data Validation:** Normalizes currency/units, verifies period alignment, enforces standalone vs. consolidated separation, rejects corrupt inputs.
3. **Financial Calculations:** Deterministic Python engine produces verified ratio packs (JSON) with input references.
4. **Document Retrieval (RAG):** Queries `pgvector` for relevant excerpts from ingested annual reports, earnings transcripts, or announcements. Each chunk carries `source_id`, `document_page`, and `publication_date`.
5. **AI Report Generation:** Provider-neutral LLM adapter receives **only** the verified financial pack + retrieved document chunks + structured JSON output schema. Prompt enforces tagging every section/claim into one of five epistemic labels:
   - `verified_fact`
   - `calculated_metric`
   - `management_commentary`
   - `analyst_interpretation`
   - `estimate_scenario` (bull / base / bear)
6. **Citation Verification:** A deterministic post-processing validator checks that:
   - Every referenced `source_id` exists in the retrieved source set for that company.
   - Quoted numeric figures match the verified financial pack within strict formatting tolerances.
   - Any unsupported citation or mismatch is either stripped, flagged as unverified, or triggers report rejection/retry.
   - **Rule:** AI is never allowed to invent a citation URL, filing date, or financial metric.

### Provider-Neutral LLM Design
An abstract interface (`LLMProvider`) defines `generate_structured(...)` and `embed(...)`. Adapters for specific providers (OpenAI, Anthropic, Gemini, or a deterministic `mock` adapter for automated testing) can be swapped via environment variables without modifying business or prompt orchestration logic.

---

## 7. Security Boundaries

- **Public Edge:** TLS/HTTPS termination, reverse proxy, CORS restricted to `ALLOWED_ORIGINS`, security headers.
- **API Gateway / FastAPI Middleware:** Rate limiting (stricter on auth and AI endpoints), request size caps, Pydantic strict input validation.
- **Authentication & Authorization Boundary:** Every private route requires validated JWT/session; every DB query for user-owned records (`watchlists`, `investment_theses`, `thesis_reviews`, `portfolio_holdings`, private `research_reports`) enforces `user_id == current_user.id`.
- **AI / External Provider Boundary:** Only public company data and minimal query context are sent to external LLM APIs—never user passwords, emails, or personal portfolio balances without explicit consent and review.
- **Data Boundary:** PostgreSQL is reachable only from the backend network (not exposed publicly). Read/write credentials are separated from migration/admin credentials in production.

---

## 8. Future Scalability Path

| Stage | Universe / Users | Architectural Approach |
| --- | --- | --- |
| **MVP (Phase 1–5)** | 20–50 companies, early beta users | Single modular FastAPI app, PostgreSQL + `pgvector`, Next.js, local/Docker Redis |
| **Growth** | 500–5,000 NSE/BSE stocks, thousands of users | Dedicated background worker pool (Celery/ARQ on Redis) for ingestion/AI jobs, read replicas for Postgres, CDN + API response caching |
| **Scale** | Full market + licensed real-time feeds | Separate ingestion & streaming market-data service, partitioned `price_history` / time-series storage, dedicated vector index/search if `pgvector` hits latency ceilings |

*Architectural Assumption (Pending Approval):* Starting with `pgvector` inside PostgreSQL avoids running a separate vector database during MVP while keeping joins between embeddings and relational source metadata transactional and simple.
