# Database Design — NEXORA

| Field | Value |
| --- | --- |
| **Document Status** | Draft v1.0 — Task 001 Foundation |
| **Target DBMS** | PostgreSQL 16+ with `pgvector` extension |
| **ORM / Migrations** | SQLAlchemy 2.x + Alembic |

---

## 1. Core Design Conventions

1. **Primary Keys:** UUIDv4 (or UUIDv7 when available) for user-facing and distributed-safe entities (`users`, `companies`, `research_reports`, `investment_theses`). Composite unique constraints enforce domain identity (e.g., `(exchange, symbol)`).
2. **Exact Monetary Numeric Types:** Use `NUMERIC(20, 4)` (or higher scale for per-share/ratio precision such as `NUMERIC(18, 6)`) for financial amounts and ratios. **Never use `FLOAT` / `REAL`** for monetary statements or accounting aggregates.
3. **Explicit `NULL` Handling:** Missing or undisclosed financial items are strictly stored as `NULL`—never defaulted to `0`.
4. **Provenance & Lineage Columns** (applied to financial, market, and calculated tables):
   - `source_id` / `source_name` — originating filing or licensed provider.
   - `published_at` (`TIMESTAMPTZ`, nullable if unknown) — official publication date/time.
   - `retrieved_at` (`TIMESTAMPTZ NOT NULL`) — ingestion timestamp.
   - `data_lineage` — enum: `reported`, `calculated`, `estimated`, `ai_generated`.
   - `currency` (`CHAR(3)`, default `'INR'`) and `unit_scale` (e.g., `'INR_CRORE'`, `'INR_LAKH'`, `'INR_ACTUAL'`).
5. **Revision Preservation:** Financial statements, quarterly results, and shareholding patterns preserve historical restatements using `revision_number`, `is_latest`, and `supersedes_id` (self-referencing FK) rather than destructive overwrites.
6. **Standalone vs. Consolidated:** Explicit `statement_scope` enum (`standalone`, `consolidated`) on all financial and ratio tables.
7. **Timestamps & Soft Delete:** `created_at` and `updated_at` (`TIMESTAMPTZ`) on all mutable tables; user deletion follows privacy/compliance workflow (hard purge or irreversible anonymization of PII).

---

## 2. Entity-Relationship Overview

```mermaid
erDiagram
    USERS ||--o{ WATCHLISTS : owns
    WATCHLISTS ||--o{ WATCHLIST_ITEMS : contains
    COMPANIES ||--o{ WATCHLIST_ITEMS : tracked_in
    COMPANIES ||--o{ STOCK_SYMBOLS : listed_as
    COMPANIES ||--o{ FINANCIAL_STATEMENTS : reports
    COMPANIES ||--o{ QUARTERLY_RESULTS : reports
    COMPANIES ||--o{ FINANCIAL_RATIOS : has
    COMPANIES ||--o{ PRICE_HISTORY : has
    COMPANIES ||--o{ SHAREHOLDING : discloses
    COMPANIES ||--o{ ANNOUNCEMENTS : publishes
    COMPANIES ||--o{ STOCK_SCORES : scored_by
    COMPANIES ||--o{ RESEARCH_REPORTS : analyzed_in
    USERS ||--o{ RESEARCH_REPORTS : requests
    RESEARCH_REPORTS }o--o{ RESEARCH_SOURCES : cites
    COMPANIES ||--o{ RESEARCH_SOURCES : sourced_for
    USERS ||--o{ PORTFOLIO_HOLDINGS : holds
    COMPANIES ||--o{ PORTFOLIO_HOLDINGS : held_in
    USERS ||--o{ INVESTMENT_THESES : writes
    COMPANIES ||--o{ INVESTMENT_THESES : subject_of
    INVESTMENT_THESES ||--o{ THESIS_REVIEWS : reviewed_by
```

---

## 3. Required Entities & Key Fields

### 3.1 `users`
Stores authenticated user accounts.
- `id` (PK, UUID)
- `email` (UNIQUE, NOT NULL, normalized lowercase)
- `password_hash` (NOT NULL, Argon2id)
- `full_name` (VARCHAR, nullable)
- `role` (ENUM: `user`, `admin`; default `user`)
- `is_active` (BOOLEAN, default `true`)
- `email_verified_at` (TIMESTAMPTZ, nullable)
- `deleted_at` (TIMESTAMPTZ, nullable — tracks deletion lifecycle)
- `created_at`, `updated_at` (TIMESTAMPTZ)

### 3.2 `companies`
Canonical identity for an Indian listed corporate entity.
- `id` (PK, UUID)
- `isin` (CHAR(12), UNIQUE, nullable if pending verification)
- `cin` (VARCHAR(21), UNIQUE, nullable — Corporate Identification Number)
- `legal_name` (VARCHAR, NOT NULL)
- `display_name` (VARCHAR, NOT NULL)
- `sector` (VARCHAR, nullable)
- `industry` (VARCHAR, nullable)
- `description` (TEXT, nullable)
- `fiscal_year_end_month` (SMALLINT, default `3` for March in India)
- `is_in_mvp_universe` (BOOLEAN, default `false`)
- `status` (ENUM: `active`, `suspended`, `delisted`)
- `created_at`, `updated_at` (TIMESTAMPTZ)

### 3.3 `stock_symbols`
Maps a company to exchange listings (NSE / BSE).
- `id` (PK, UUID)
- `company_id` (FK → `companies.id`, NOT NULL)
- `exchange` (ENUM: `NSE`, `BSE`, NOT NULL)
- `symbol` (VARCHAR(32), NOT NULL — e.g., ticker symbol or BSE scrip code)
- `series` (VARCHAR(16), nullable — e.g., `EQ`)
- `is_primary` (BOOLEAN, default `false`)
- `listing_date` (DATE, nullable)
- `delisting_date` (DATE, nullable)
- `UNIQUE (exchange, symbol)`

### 3.4 `financial_statements`
Annual (and full-period) Income Statement, Balance Sheet, and Cash Flow Statement.
- `id` (PK, UUID)
- `company_id` (FK → `companies.id`, NOT NULL)
- `statement_type` (ENUM: `income_statement`, `balance_sheet`, `cash_flow`)
- `statement_scope` (ENUM: `standalone`, `consolidated`, NOT NULL)
- `fiscal_year` (SMALLINT, NOT NULL — e.g., `2025` for FY25 ending Mar 2025)
- `period_start`, `period_end` (DATE, NOT NULL)
- `currency` (CHAR(3), default `'INR'`)
- `unit_scale` (VARCHAR(16), NOT NULL — e.g., `'INR_CRORE'`)
- `line_items` (JSONB, NOT NULL — normalized key → `NUMERIC` string/null map so schema handles sector-specific items like banks/NBFCs cleanly, paired with typed core indexed columns as needed)
  - *Alternative/Hybrid note:* Core universal columns (`revenue`, `ebitda`, `ebit`, `pat`, `total_assets`, `total_equity`, `total_debt`, `operating_cash_flow`, `capex`) can be promoted to explicit nullable `NUMERIC(20,4)` columns for fast SQL screening while `line_items` retains full granular disclosure.
- `revision_number` (INTEGER, default `1`)
- `is_latest` (BOOLEAN, default `true`)
- `supersedes_id` (FK → `financial_statements.id`, nullable)
- `data_lineage` (ENUM: `reported`, `calculated`, `estimated`, `ai_generated`, default `'reported'`)
- `source_id` (FK → `research_sources.id`, nullable)
- `published_at`, `retrieved_at` (TIMESTAMPTZ)
- `UNIQUE (company_id, statement_type, statement_scope, period_end, revision_number)`

### 3.5 `quarterly_results`
Quarterly financial disclosures for QoQ/YoY and TTM calculations.
- `id` (PK, UUID)
- `company_id` (FK → `companies.id`, NOT NULL)
- `statement_scope` (ENUM: `standalone`, `consolidated`, NOT NULL)
- `fiscal_year` (SMALLINT, NOT NULL)
- `fiscal_quarter` (SMALLINT, CHECK `1..4`, NOT NULL)
- `period_start`, `period_end` (DATE, NOT NULL)
- `is_audited` (BOOLEAN, nullable)
- `currency` (CHAR(3), default `'INR'`)
- `unit_scale` (VARCHAR(16), NOT NULL)
- Core nullable `NUMERIC(20,4)` columns (revenue, operating profit, interest, depreciation, PBT, tax, PAT, EPS basic/diluted) + `line_items` (JSONB)
- `revision_number`, `is_latest`, `supersedes_id`
- `data_lineage`, `source_id`, `published_at`, `retrieved_at`
- `UNIQUE (company_id, statement_scope, period_end, revision_number)`

### 3.6 `financial_ratios`
Outputs of the **deterministic Python financial engine** (never LLM-generated).
- `id` (PK, UUID)
- `company_id` (FK → `companies.id`, NOT NULL)
- `statement_scope` (ENUM: `standalone`, `consolidated`, NOT NULL)
- `period_type` (ENUM: `annual`, `quarterly`, `ttm`)
- `period_end` (DATE, NOT NULL)
- `metric_key` (VARCHAR(64), NOT NULL — e.g., `roe`, `roce`, `debt_to_equity`, `operating_margin`, `fcf_yield`, `pe_ratio`)
- `metric_value` (NUMERIC(18, 6), nullable)
- `null_reason` (VARCHAR(64), nullable — e.g., `negative_denominator`, `missing_input`, `not_applicable_financials`)
- `formula_version` (VARCHAR(32), NOT NULL — e.g., `ratio_engine_v1`)
- `input_refs` (JSONB, NOT NULL — references to exact statement/price IDs used)
- `data_lineage` (ENUM, default `'calculated'`)
- `calculated_at` (TIMESTAMPTZ, NOT NULL)
- `UNIQUE (company_id, statement_scope, period_type, period_end, metric_key, formula_version)`

### 3.7 `price_history`
Daily OHLCV & corporate-action-adjusted price records (licensed data only).
- `id` (BIGSERIAL, PK)
- `symbol_id` (FK → `stock_symbols.id`, NOT NULL)
- `trade_date` (DATE, NOT NULL)
- `open_price`, `high_price`, `low_price`, `close_price` (NUMERIC(18, 4), nullable)
- `adjusted_close` (NUMERIC(18, 4), nullable)
- `adjustment_factor` (NUMERIC(18, 8), nullable — tracks splits/bonuses without overwriting raw prices)
- `volume` (BIGINT, nullable)
- `turnover` (NUMERIC(22, 4), nullable)
- `source_name` (VARCHAR(64), NOT NULL)
- `retrieved_at` (TIMESTAMPTZ, NOT NULL)
- `UNIQUE (symbol_id, trade_date, source_name)`

*(Note: For corporate actions themselves, a dedicated `corporate_actions` table can be added in Phase 2 to log splits, bonuses, dividends, and rights issues with ex-dates and ratios.)*

### 3.8 `shareholding`
Quarterly shareholding pattern disclosures.
- `id` (PK, UUID)
- `company_id` (FK → `companies.id`, NOT NULL)
- `period_end` (DATE, NOT NULL)
- `promoter_pct`, `fii_pct`, `dii_pct`, `public_pct`, `other_pct` (NUMERIC(7, 4), nullable)
- `promoter_pledged_pct` (NUMERIC(7, 4), nullable)
- `total_shares` (BIGINT, nullable)
- `revision_number`, `is_latest`, `source_id`, `published_at`, `retrieved_at`
- `UNIQUE (company_id, period_end, revision_number)`

### 3.9 `announcements`
Corporate filings, earnings intimations, and board announcements.
- `id` (PK, UUID)
- `company_id` (FK → `companies.id`, NOT NULL)
- `exchange` (ENUM: `NSE`, `BSE`, `COMPANY_IR`, nullable)
- `category` (VARCHAR(64), nullable — e.g., `earnings`, `governance`, `corporate_action`, `regulatory`)
- `headline` (TEXT, NOT NULL)
- `summary` (TEXT, nullable)
- `document_url` (TEXT, nullable)
- `published_at`, `retrieved_at` (TIMESTAMPTZ)
- `source_id` (FK → `research_sources.id`, nullable)

### 3.10 `research_sources`
Authoritative source registry for provenance and AI citation verification (future home for `pgvector` chunk table `document_chunks`).
- `id` (PK, UUID)
- `company_id` (FK → `companies.id`, nullable — nullable for macro/sector sources)
- `source_type` (ENUM: `annual_report`, `quarterly_filing`, `earnings_transcript`, `investor_presentation`, `exchange_announcement`, `licensed_api`, `news_article`)
- `title` (TEXT, NOT NULL)
- `publisher` (VARCHAR(128), NOT NULL)
- `source_url` (TEXT, nullable)
- `external_ref` (VARCHAR(255), nullable — filing ID / checksum)
- `content_sha256` (CHAR(64), nullable — immutability verification)
- `published_at`, `retrieved_at` (TIMESTAMPTZ)
- `licensing_status` (ENUM: `public_filing`, `licensed`, `restricted_link_only`, `pending_review`)

### 3.11 `research_reports`
Saved AI-generated research reports with full audit trail.
- `id` (PK, UUID)
- `company_id` (FK → `companies.id`, NOT NULL)
- `user_id` (FK → `users.id`, nullable for future curated system reports)
- `report_type` (ENUM: `full_fundamental`, `risk_brief`, `qa_response`)
- `status` (ENUM: `pending`, `completed`, `failed`, `rejected_verification`)
- `structured_content` (JSONB, NOT NULL — sections tagged by `verified_fact`, `calculated_metric`, `management_commentary`, `analyst_interpretation`, `estimate_scenario`)
- `cited_source_ids` (UUID[] or join table `research_report_sources`)
- `verification_summary` (JSONB — results of deterministic citation/number checks)
- `llm_provider`, `llm_model`, `prompt_version` (VARCHAR)
- `data_lineage` (ENUM, default `'ai_generated'`)
- `created_at` (TIMESTAMPTZ)

### 3.12 `stock_scores`
Optional deterministic composite scoring snapshots (e.g., quality, profitability, balance sheet, valuation). *Never presented as personalized buy/sell advice.*
- `id` (PK, UUID)
- `company_id` (FK → `companies.id`, NOT NULL)
- `score_date` (DATE, NOT NULL)
- `methodology_version` (VARCHAR(32), NOT NULL)
- `score_type` (VARCHAR(64), NOT NULL — e.g., `quality`, `growth`, `leverage_safety`)
- `score_value` (NUMERIC(6, 2), nullable)
- `components` (JSONB — exact underlying deterministic metrics & weights)
- `data_lineage` (ENUM, default `'calculated'`)
- `calculated_at` (TIMESTAMPTZ)

### 3.13 `watchlists` & `watchlist_items`
User-isolated company watchlists.
- `watchlists`: `id` (PK), `user_id` (FK → `users.id`, NOT NULL), `name` (VARCHAR(100), NOT NULL), `description` (TEXT, nullable), `created_at`, `updated_at`.
- `watchlist_items`: `id` (PK), `watchlist_id` (FK → `watchlists.id`, ON DELETE CASCADE), `company_id` (FK → `companies.id`, NOT NULL), `notes` (TEXT, nullable), `added_at` (TIMESTAMPTZ). `UNIQUE (watchlist_id, company_id)`.

### 3.14 `portfolio_holdings` *(Post-MVP)*
Manually entered user holdings (no brokerage credentials stored).
- `id` (PK, UUID)
- `user_id` (FK → `users.id`, NOT NULL)
- `company_id` (FK → `companies.id`, NOT NULL)
- `quantity` (NUMERIC(18, 4), NOT NULL, CHECK `>= 0`)
- `average_buy_price` (NUMERIC(18, 4), NOT NULL, CHECK `>= 0`)
- `currency` (CHAR(3), default `'INR'`)
- `notes` (TEXT, nullable)
- `created_at`, `updated_at` (TIMESTAMPTZ)

*(Note: When realized P&L is implemented post-MVP, pair this with a `portfolio_transactions` ledger table rather than mutating averages destructively.)*

### 3.15 `investment_theses`
User-authored investment theses linked to a company.
- `id` (PK, UUID)
- `user_id` (FK → `users.id`, NOT NULL)
- `company_id` (FK → `companies.id`, NOT NULL)
- `title` (VARCHAR(200), NOT NULL)
- `status` (ENUM: `active`, `monitoring`, `invalidated`, `archived`)
- `rationale` (TEXT, NOT NULL)
- `key_assumptions` (JSONB, NOT NULL — structured list of assumptions & measurable signals)
- `key_risks` (JSONB, NOT NULL)
- `expected_catalysts` (JSONB, NOT NULL)
- `baseline_period_end` (DATE, nullable — financials snapshot when thesis was written)
- `created_at`, `updated_at` (TIMESTAMPTZ)

### 3.16 `thesis_reviews`
Structured 30-, 60-, and 90-day (and ad-hoc) reviews comparing original assumptions with subsequent results.
- `id` (PK, UUID)
- `thesis_id` (FK → `investment_theses.id`, ON DELETE CASCADE, NOT NULL)
- `user_id` (FK → `users.id`, NOT NULL — denormalized for fast owner-scoped enforcement)
- `review_horizon_days` (SMALLINT, nullable — `30`, `60`, `90`, or `NULL` for ad-hoc)
- `due_date` (DATE, NOT NULL)
- `completed_at` (TIMESTAMPTZ, nullable)
- `outcome` (ENUM: `pending`, `intact`, `needs_monitoring`, `invalidated`)
- `assumption_comparison` (JSONB, nullable — original assumption vs. observed outcome)
- `notes` (TEXT, nullable)
- `created_at`, `updated_at` (TIMESTAMPTZ)

---

## 4. Planned `pgvector` Extension Table (Phase 4)

- `document_chunks`: `id`, `source_id` (FK → `research_sources.id`), `company_id` (FK → `companies.id`), `chunk_index`, `page_number`, `section_heading`, `content_text`, `token_count`, `embedding` (`VECTOR(...)`, dimension matched to chosen embedding model), `embedding_model`, `created_at`.

*Design Note:* Keep `embedding` dimension configurable via migration once the embedding provider/model is selected.

---

## 5. Indexing Strategy (Planned)

- **Search:** `pg_trgm` / lowercased B-tree indexes on `companies.display_name`, `companies.legal_name`, and `stock_symbols.symbol`.
- **Financial Queries:** Composite indexes on `(company_id, statement_scope, is_latest, period_end DESC)`.
- **Ratios & Screener:** `(company_id, statement_scope, period_type, metric_key, period_end DESC)` and `(metric_key, period_end, metric_value)`.
- **Price History:** `(symbol_id, trade_date DESC)`.
- **User Isolation:** Leading `user_id` indexes on `watchlists`, `investment_theses`, `thesis_reviews`, `portfolio_holdings`, and `research_reports`.
- **Vector Search:** HNSW index on `document_chunks.embedding` (added in Phase 4 when chunks scale).
