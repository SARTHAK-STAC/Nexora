# Product Requirements Document (PRD) — NEXORA

| Field | Value |
| --- | --- |
| **Product Name** | NEXORA (working brand name; trademark/domain not yet verified) |
| **Tagline** | *Understand every stock. Before you invest.* |
| **Subtitle** | *Intelligence for Better Investing* |
| **Initial Market** | Indian equities (NSE & BSE) |
| **Document Status** | Draft v1.0 — Task 001 Foundation |
| **Stage** | Pre-implementation / Architecture & Requirements |

---

## 1. Product Vision

**NEXORA** is a premium, AI-powered Indian stock research and investment intelligence platform built as a commercially viable fintech SaaS startup.

Its purpose is to help investors truly understand Indian listed companies before committing capital—combining verified financial statements, deterministic ratio calculations, peer benchmarking, evidence-backed AI research, basic technical context, and disciplined investment thesis tracking in one calm, terminal-grade workspace.

Unlike generic retail trading apps designed to drive frequent transactions, NEXORA optimizes for **clarity, accuracy, source traceability, and long-term investor judgment**.

---

## 2. Target Customers & Problems Solved

### Target Audience
1. **Beginner Investors** who want to move beyond tips, social media, and headlines to understand what a business actually earns, owes, and risks.
2. **Active Retail Investors** who research NSE/BSE companies across multiple fragmented sites, PDFs, spreadsheets, and filings.
3. **Experienced Market Participants** who want fast, verifiable synthesis of annual reports, quarterly results, shareholding shifts, and peer comparisons without sacrificing data integrity.

### Core Problems Solved
- **Fragmentation:** Fundamental statements, shareholding data, exchange announcements, charts, and personal research notes live across disconnected tools.
- **Unverified AI Outputs:** General-purpose LLMs hallucinate financial numbers, mix up standalone vs. consolidated figures, and invent citations.
- **Weak Investor Discipline:** Retail investors rarely document *why* they bought a stock, what assumptions mattered, or review those assumptions systematically after 30, 60, and 90 days.
- **Information Overload:** Company filings and annual reports are dense; key risks, cash-flow divergences, and margin drivers are easy to miss.

---

## 3. User Personas

| Persona | Profile | Primary Needs | Key Frustrations |
| --- | --- | --- | --- |
| **Aarav — The Curious Beginner** | 24–32, salaried professional investing monthly in Indian equities | Plain-language explanations of financials, key risks, and valuation context without jargon | Intimidated by raw PDFs and noisy "buy/sell" tip channels |
| **Priya — The Disciplined Retail Researcher** | 28–42, builds a concentrated portfolio over weekends | Clean annual/quarterly statements, reliable ROE/ROCE/cash-flow ratios, peer comparison, thesis tracking | Spends hours copying numbers into spreadsheets and reconciling standalone vs. consolidated data |
| **Rohan — The Experienced Participant** | 35–55, manages significant personal capital | Fast access to verified numbers, historical revisions, shareholding trends, citation-backed risk flags | Distrusts consumer apps that hide formulas, round poorly, or show unsourced AI summaries |

---

## 4. Design Direction (Future Frontend)

NEXORA targets a **premium financial research terminal aesthetic**:
- **Color Palette:** Deep charcoal / near-black background, warm amber/gold accents, clean white primary typography, muted grey secondary labels.
- **Layout:** Space-efficient, data-dense where appropriate, restrained motion, responsive desktop and mobile layouts.
- **Charts:** Clean, legible financial charts (initially via Recharts) without visual clutter.
- **Explicitly Avoid:** Generic admin-dashboard templates, excessive gradients, overloaded cards, unnecessary glassmorphism, cartoonish illustrations, fake stock data, and decorative non-functional widgets.

*Frontend implementation is intentionally deferred until after Task 001 approval.*

---

## 5. Full Product Modules

### Module A — Market Overview *(Post-MVP / Partial in Later Phases)*
- Nifty 50 and Sensex headline views.
- Market breadth (advances vs. declines).
- Sector performance breakdown.
- Top gainers and losers.
- Curated market news feed.

### Module B — Stock Intelligence *(Core MVP)*
- Company profile (business overview, sector, industry, listing metadata).
- Dual exchange mapping: NSE symbol, BSE scrip code, ISIN.
- Annual financial statements (Income Statement, Balance Sheet, Cash Flow) — **explicitly distinguishing standalone vs. consolidated**.
- Quarterly financial statements and QoQ/YoY trends.
- Revenue and profit growth metrics (YoY, multi-year CAGR where data permits).
- Profitability ratios (Gross Margin, Operating Margin, Net Margin, ROE, ROCE).
- Cash flow analysis (Operating Cash Flow, CapEx, Free Cash Flow, OCF/PAT conversion).
- Balance sheet health (Debt-to-Equity, Interest Coverage, Current Ratio, Net Debt).
- Shareholding patterns (Promoters, FIIs, DIIs, Public, pledged shares where disclosed).
- Valuation metrics (P/E, P/B, EV/EBITDA, Market Cap, Dividend Yield) — tied to licensed price timestamps.
- Peer comparison within the same sector/industry.

### Module C — AI Research Studio *(Core MVP)*
- Evidence-backed company research report generation.
- Fundamental analysis explanations grounded exclusively in verified financial engine outputs.
- Structured **bull, base, and bear** scenario framing (assumptions explicitly labeled as estimates/scenarios, never facts).
- Risk identification linked to filings, balance sheet trends, or disclosures.
- Financial question answering scoped to retrieved documents and verified metrics.
- Inline source citations mapped to stored `research_sources` records.
- Research report history per company and user.
- Explicit visual separation between:
  1. Verified facts
  2. Calculated metrics
  3. Management commentary
  4. Analyst interpretations
  5. Estimates and scenarios

### Module D — Technical Intelligence *(Basic Charts in MVP; Full Suite Post-MVP)*
- **MVP:** Basic price history and volume chart (subject to licensed/compliant EOD data).
- **Post-MVP:** Candlestick charts, RSI, MACD, moving averages (SMA/EMA), volume analysis, historical volatility, and support/resistance tools.

### Module E — Portfolio Intelligence *(Post-MVP)*
- Manually entered holdings (no brokerage integration).
- Average purchase price calculation.
- Unrealized and realized P&L tracking.
- Asset allocation and sector exposure breakdown.
- Concentration and risk analytics.

### Module F — Investment Thesis Tracker *(Core MVP)*
- Create and save a structured investment thesis for any tracked company.
- Record reasons for considering the company.
- Record key risks and explicit assumptions (with measurable criteria where possible).
- Save expected catalysts and target dates.
- Scheduled review checkpoints at **30, 60, and 90 days**.
- Side-by-side comparison of original assumptions vs. subsequent reported results and events.

### Module G — News Intelligence *(Post-MVP)*
- Exchange company announcements and earnings updates.
- Automated news categorization (earnings, governance, M&A, regulatory, macro).
- Sentiment classification with confidence and source tracking.
- Full attribution to original publishers/filings (no unauthorized republication).

### Module H — Stock Screener *(Post-MVP)*
- Multi-factor filtering across revenue growth, profit growth, ROE, ROCE, debt metrics, and valuation ratios.
- Saved custom screens per user.
- Export or jump directly to stock intelligence or peer comparison.

---

## 6. Initial MVP Scope

To prioritize **financial accuracy, clean UX, and engineering velocity**, the first release supports **20–50 Indian listed companies**.

### Included in MVP (12 Priorities)
1. Company search (name, NSE symbol, BSE code, ISIN).
2. Company profiles.
3. Financial statements (annual & quarterly, standalone vs. consolidated).
4. Deterministic financial ratio calculations.
5. Fundamental analysis views.
6. Peer comparison across curated sector peers.
7. AI research reports (grounded in verified data + retrieved documents).
8. Evidence-backed risk identification.
9. Basic technical/price charts (EOD/delayed per licensing status).
10. User authentication (registration, login, session security, account deletion).
11. Watchlists.
12. Investment thesis tracking (with 30/60/90-day review workflow).

### Explicitly Excluded from MVP
- Brokerage integrations or order execution.
- Automated/algorithmic trading.
- Options, futures, or derivatives (F&O) analytics.
- Social trading, community tips, or leaderboards.
- Personalized buy/sell recommendations or price-target advisory (pending SEBI legal review).
- Real-time tick-by-tick market feeds.

---

## 7. Core User Journeys

### Journey 1 — Discover & Evaluate a Stock
1. User searches for a company (e.g., by name or NSE symbol) within the 20–50 company MVP universe.
2. User opens the Company Profile and verifies exchange symbols, sector, and latest reporting period.
3. User inspects annual/quarterly financials (toggling between standalone and consolidated where available) and deterministic ratios with visible source/period metadata.
4. User opens Peer Comparison to benchmark margins, growth, leverage, and return ratios against sector peers.

### Journey 2 — Generate Evidence-Backed AI Research
1. From a company page, user requests an AI Research Report (or asks a targeted financial question).
2. Backend retrieves verified financial metrics from PostgreSQL and relevant chunks from ingested filings via `pgvector`.
3. AI generates a structured report separating verified facts, calculated metrics, management commentary, interpretations, and bull/base/bear scenarios.
4. Citation verification validates that every cited source ID and quoted figure resolves to stored records before presenting the report.
5. Report is saved to the user's Research History.

### Journey 3 — Save & Review an Investment Thesis
1. User adds a company to a Watchlist and clicks "Create Investment Thesis".
2. User documents rationale, key assumptions, risks, and expected catalysts.
3. NEXORA creates review reminders/checkpoints at **30, 60, and 90 days**.
4. At each checkpoint, user reviews new quarterly results/announcements side by side with original assumptions and logs a review outcome (intact / monitor / invalidated).

---

## 8. Functional Requirements

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-01 | System shall store and search companies by legal name, common name, NSE symbol, BSE code, and ISIN. | MVP |
| FR-02 | Every financial line item and ratio shall include reporting period, statement scope (`standalone`/`consolidated`), source reference, publication date, retrieval timestamp, and lineage tag (`reported`/`calculated`/`estimated`/`ai_generated`). | MVP |
| FR-03 | Missing financial values shall be stored and displayed as `NULL` / "Not Available"—never silently converted to `0`. | MVP |
| FR-04 | All financial ratios and growth metrics shall be computed by deterministic, unit-tested Python functions—never by an LLM. | MVP |
| FR-05 | Users shall be able to compare at least 2–5 companies within the MVP universe side by side on key metrics. | MVP |
| FR-06 | AI research reports shall attach verifiable source IDs for factual claims and explicitly flag claims lacking direct source evidence. | MVP |
| FR-07 | Authenticated users shall create, edit, and delete personal watchlists isolated from all other users. | MVP |
| FR-08 | Authenticated users shall create investment theses and record structured 30/60/90-day reviews referencing historical versions. | MVP |
| FR-09 | Users shall be able to request permanent account deletion and data export in compliance with privacy requirements. | MVP |
| FR-10 | System shall display clear data-freshness and AI/regulatory disclosures wherever research outputs appear. | MVP |

---

## 9. Non-Functional Requirements

| Category | Requirement |
| --- | --- |
| **Accuracy & Integrity** | Financial calculations reproducible to defined decimal precision using `Decimal` (no floating-point drift on monetary aggregates). Historical revisions preserved via versioning. |
| **Performance** | Target p95 < 300ms for cached/indexed standard API reads (search, profile, statements, watchlists). AI generation runs asynchronously or with streaming/clear timeout budgets. |
| **Security** | Argon2id password hashing, JWT/session best practices, strict user-level data isolation, parameterized queries, rate limiting, environment-only secrets. See [SECURITY.md](SECURITY.md). |
| **Reliability** | Automated unit tests for every ratio formula, integration tests for API auth/isolation, graceful degradation when AI or external providers are unavailable. |
| **Auditability** | Structured logs (without PII/secrets), immutable source references for financial records, and versioned prompt/model metadata on every AI report. |
| **Scalability** | Stateless FastAPI workers and Next.js frontend; PostgreSQL + `pgvector` and Redis ready for horizontal scaling beyond the initial 50-company universe. |
| **Regulatory Readiness** | Zero personalized buy/sell recommendations in MVP; architecture preserves audit trails required if SEBI RA/IA compliance is later pursued. |

---

## 10. MVP Acceptance Criteria

The MVP is considered ready for private beta when:
1. 20–50 Indian listed companies have verified, source-attributed annual and quarterly financial statements loaded (standalone and consolidated clearly distinguished).
2. 100% of implemented financial ratio functions have deterministic automated unit tests covering normal cases, negative denominators (e.g., negative equity/losses), and missing (`NULL`) values.
3. No UI surface substitutes missing financial values with zero or displays unsourced mock numbers.
4. AI research pipeline separates data retrieval, calculation, generation, and citation verification, with automated tests confirming fabricated citation IDs are rejected or stripped.
5. User authentication, watchlist isolation, and investment thesis CRUD + 30/60/90-day reviews pass authorization tests verifying cross-user access is denied.
6. Data licensing status for all active datasets is documented and approved; Indian securities-law review is completed before public commercial launch.
