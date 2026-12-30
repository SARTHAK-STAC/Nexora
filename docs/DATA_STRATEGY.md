# Data & Licensing Strategy — NEXORA

| Field | Value |
| --- | --- |
| **Document Status** | Draft v1.0 — Task 001 Foundation |
| **Scope** | Indian equities (NSE & BSE) — fundamentals, filings, prices, news |
| **Important Rule** | No paid provider integrated and no scraping permitted until terms/licensing are reviewed |

---

## 1. Core Principle

> **Publicly accessible does not mean legally free for commercial redistribution.**

NEXORA is a commercial fintech SaaS platform. Building on scraped exchange pages or unverified free APIs creates severe legal, operational, and data-accuracy risks. Every data source integrated into NEXORA must pass:
1. **Legal/Licensing Review** (redistribution, display vs. non-display, derived data rights, retention).
2. **Data Quality Review** (standalone vs. consolidated clarity, restatements, corporate actions).
3. **Fallback & Provenance Design** (source tracking, auditability, graceful handling of outages).

---

## 2. Data Source Categories & Licensing Differences

### A. Official Company Disclosures (Investor Relations / Annual Reports / Presentations)
- **Examples:** Annual reports, quarterly investor presentations, earnings call transcripts, statutory financial results published on company IR pages and mandated under SEBI LODR.
- **Characteristics:** Highest primary-source authority for fundamentals, management commentary, risks, and footnotes.
- **Licensing Notes:** Even though companies publish PDFs publicly for investors, commercial *re-hosting* or *verbatim redistribution* of full PDFs/transcripts should be reviewed for copyright and attribution terms. Linking to the original official document URL and extracting factual financial metrics or short attributed excerpts for analysis is generally lower risk than redistributing third-party formatted transcripts—**confirm with legal counsel**.
- **Best Role in NEXORA:** Ground-truth verification, RAG document excerpts for AI Research Studio, citation targets.

### B. NSE & BSE Corporate Filings (Announcements, XBRL Financial Results, Shareholding)
- **Examples:** Exchange filings under SEBI Listing Obligations and Disclosure Requirements (LODR)—quarterly results, shareholding patterns, board meeting outcomes, corporate actions.
- **Characteristics:** Standardized, timely, authoritative for listed Indian equities.
- **Licensing Notes:** NSE and BSE terms of use generally restrict automated scraping and commercial redistribution of exchange portal content without authorization. Direct programmatic access or commercial redistribution typically requires formal licensing through exchange data arms (e.g., **NSE Data & Analytics Limited**, formerly *DotEx International Limited*, for NSE; BSE's official data vending arm for BSE) or an authorized downstream vendor.
- **Best Role in NEXORA:** Primary structured feed for statements, shareholding, and announcements *once an authorized access path or licensing agreement is in place*.

### C. Licensed Historical & End-of-Day (EOD) Market Data
- **Examples:** Daily OHLCV, adjusted close (splits/bonuses/dividends), bhavcopies, index history (Nifty 50, Sensex, sectoral indices).
- **Characteristics:** Lower cost and far simpler infrastructure than live streaming feeds; sufficient for fundamental research, valuation ratios, and basic technical charts.
- **Licensing Notes:** Commercial apps displaying historical/EOD prices or using them in non-display calculations (e.g., P/E, historical volatility) must review NSE/BSE display vs. non-display fee schedules or license through an authorized EOD vendor.
- **Best Role in NEXORA:** **Recommended MVP price-data tier** (EOD or delayed data, clearly timestamped).

### D. Licensed Live / Real-Time Market Data
- **Examples:** Streaming Level 1 (best bid/ask), Level 2 (market depth), or Level 3 / Tick-by-Tick (TBT) feeds.
- **Characteristics:** Requires dedicated infrastructure (leased lines/PoPs for direct feeds or authorized vendor APIs), entitlement tracking, and per-user/enterprise variable exchange royalties.
- **Licensing Notes:** **NSE Data & Analytics Ltd.** and BSE enforce strict commercial redistribution agreements, per-user reporting, and audits separating *Display Usage* from *Non-Display Usage*. Unauthorized scraping or proxying live prices carries significant legal and financial liability.
- **Best Role in NEXORA:** **Explicitly deferred beyond MVP.** Not required for fundamental research and thesis tracking.

### E. News Feeds
- **Examples:** Financial news wires, business press RSS/APIs, exchange press releases.
- **Characteristics:** Timely context on earnings reactions, management changes, and regulatory actions.
- **Licensing Notes:** News publishers own copyright over articles. Displaying full article text without a syndication license is prohibited. Commercial apps should license a news API/aggregator, display only headlines + brief attributed metadata + outbound link, and track source publication timestamps.
- **Best Role in NEXORA:** Module G (News Intelligence — post-MVP).

### F. Third-Party Financial & Fundamental Data APIs
- **Examples (for future evaluation — no endorsements or active integrations):**
  - *Enterprise/Institutional:* LSEG (Refinitiv), S&P Global Market Intelligence (Capital IQ), FactSet, Bloomberg, CMIE Prowess.
  - *Domestic/Developer-oriented Indian vendors:* Authorized NSE/BSE data vendors (e.g., TrueData, Global Datafeeds, Ticker Data / authorized EOD/fundamental providers).
  - *Global financial APIs with varying Indian coverage:* Evaluate carefully for standalone vs. consolidated accuracy, INR reporting conventions, and commercial redistribution rights.
- **Licensing Notes:** Always verify whether the vendor's license covers **downstream redistribution to SaaS end users**, **caching/storage in PostgreSQL**, **use as LLM/AI context**, and **displaying derived ratios**.

---

## 3. Data Source Comparison Matrix

| Category | Authority | Freshness | Commercial Cost Profile *(Indicative, Unverified)* | Redistribution Risk | MVP Priority |
| --- | --- | --- | --- | --- | --- |
| Company IR PDFs / Disclosures | Very High | Quarterly / Event | Low direct cost; high parsing/review cost | Low–Medium (review PDF/transcript re-hosting) | **High** (verified universe of 20–50) |
| NSE/BSE Filings (Licensed/Authorized) | Very High | Near-real-time / Daily | Medium–High (depends on vendor vs. direct) | High if scraped; Low if licensed | **High** (target via licensed vendor) |
| EOD / Historical Market Data | High | End-of-Day | Low–Medium (entry commercial vendor tier) | High if unauthorized | **High** (MVP charts & valuations) |
| Live Streaming Market Data | Very High | Sub-second | High (fixed + per-user royalties + infra) | Very High if unauthorized | **Excluded from MVP** |
| Licensed News APIs | Medium–High | Real-time / Hourly | Medium (API subscription + attribution rules) | High if full text republished | **Post-MVP** |
| Third-Party Fundamental APIs | Medium–High | Daily / Quarterly | Low–High (varies widely by coverage & rights) | High if SaaS redistribution excluded | **Evaluate for MVP/Growth** |

*Note: Exact vendor pricing, minimums, and royalty structures change frequently and **have not been quoted or verified**. Obtain formal written quotes before budgeting or committing.*

---

## 4. Open Licensing Questions to Resolve Before Production

Before integrating any external provider or launching publicly, obtain written answers to:
1. Does the agreement explicitly permit **commercial SaaS display** to registered end users?
2. Does it permit **non-display usage** (deterministic ratio computation, screening, backtesting)?
3. Does it permit **persistent storage and historical archiving** (including restated periods) inside NEXORA's PostgreSQL database?
4. Does it permit sending excerpts/numbers to **external third-party LLM APIs** for summarization and research generation (without training those models)?
5. What **attribution, copyright notices, and data-delay labels** must be displayed in the UI?
6. What happens to stored historical data if the vendor subscription is terminated?
7. Are corporate actions (splits, bonuses, rights issues, demergers) pre-adjusted, or are adjustment factors supplied separately?

---

## 5. Financial Data Handling Standards (Operational Policy)

- **No Scraping Without Permission:** Automated crawlers/scrapers targeting NSE, BSE, news sites, or competitor platforms are prohibited unless written permission and ToS compliance are documented.
- **No Invented / Synthetic Production Data:** Seed data for local UI development (when built later) must be clearly marked as synthetic fixtures and never mixed into production tables.
- **Standalone vs. Consolidated:** Always store both scopes when disclosed; default views must clearly label which scope is active.
- **Corporate Actions:** Raw unadjusted historical prices must be preserved alongside adjustment factors so past P/E and per-share calculations remain auditable.
- **Provenance Mandatory:** Every ingested record stores `source_name`, `source_reference`, `published_at`, and `retrieved_at`.

---

## 6. Phased Sourcing & Fallback Strategy

1. **MVP Development & Internal Validation (20–50 companies):**
   - Build ingestion and validation adapters against **official company disclosures** and **test fixtures** for unit/integration testing.
   - Do not expose live scraped data publicly.
2. **Pre-Launch / Private Beta:**
   - Shortlist 2–3 authorized Indian data vendors for EOD prices + standardized fundamentals; compare licensing terms against Section 4 checklist.
   - Execute written commercial agreement before onboarding paying or external beta users.
3. **Commercial Growth & Fallback:**
   - Maintain provider-neutral adapter interfaces (`apps/api/app/providers/data/`) so a primary vendor outage or pricing shift allows switching to a secondary licensed provider without rewriting database models or the financial engine.
   - On vendor downtime, continue serving last verified snapshots with clear `"Data as of <timestamp>"` indicators rather than failing silently or substituting stale values unannounced.
