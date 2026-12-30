# Financial Data Source Feasibility — NEXORA

| Field | Value |
| --- | --- |
| **Document Status** | Draft v1.0 — Task 003A |
| **Scope** | Non-financial Indian listed equities (NSE & BSE) — corporate fundamentals, filings, disclosures |
| **Last Reviewed** | 2026-12-30 |
| **Compliance Rule** | Public accessibility does **not** grant commercial redistribution rights. No unapproved commercial source is integrated. |

---

## 1. Purpose

This document evaluates candidate Indian equity financial-data sources across legal permissions, access mechanisms, historical depth, attribution obligations, AI/storage restrictions, and pricing visibility.

Every statement is categorized by verification confidence:
- **Verified (Public Source):** Confirmed from official exchange/vendor documentation or terms discovered during research.
- **Unknown / Unverified:** Not publicly confirmed; requires direct written vendor inquiry.
- **Requires Legal / Licensing Approval:** Must be cleared by qualified counsel or a signed commercial agreement before production use.

---

## 2. Candidate Data Sources

### 2.1 NSE Official Disclosures & Filings (via NSE Data & Analytics Ltd.)

| Field | Assessment |
| --- | --- |
| **Available data** | Listed company corporate filings under SEBI LODR: quarterly/annual financial results (PDF & XBRL), shareholding patterns, corporate governance reports, board meeting outcomes, material event announcements, and market/index data. |
| **Access method** | Public web portal lookup for individuals; authorized commercial feeds/APIs/leased-line delivery through **NSE Data & Analytics Limited (NDAL, formerly DotEx International Limited)**. |
| **Historical coverage** | **Unknown / Unverified** exact bulk API backfill depth per product tier; public filings span multiple years depending on disclosure category. |
| **Update frequency** | Event-driven / quarterly for corporate disclosures; EOD, delayed, or real-time streaming for licensed market data tiers. |
| **API / download availability** | XBRL/PDF downloads on public portal; formal commercial data-vending feeds via NDAL onboarding. **Do not automate scraping of NSE web portals.** |
| **Commercial-use & redistribution** | **Restricted.** Commercial redistribution, display in a public SaaS app, or repackaging XBRL/market data requires an explicit data-vending agreement with NSE Data & Analytics Ltd. |
| **Attribution requirements** | Governed by the NDAL agreement and NSE Data Usage & Sharing Policy (exact wording **Unknown / Unverified** until contract review). |
| **Storage, caching & AI restrictions** | Regulated by NDAL licensing (display vs. non-display usage, persistence, audits). Whether excerpts/metrics may be passed to third-party LLM APIs is **Unknown / Unverified — Requires Legal Approval**. |
| **Pricing / licensing** | Board-approved tariff structure varies by asset class, depth, display vs. non-display, and per-user vs. enterprise model. Exact corporate-filings feed quotes are **not publicly verified**. |
| **Verification status & URLs** | Verified identity/role of NDAL & Data Sharing Policy via NSE portals (`https://www.nseindia.com`, `https://www.nseindia.in`). Exact XBRL commercial tariff sheet **Unverified**. |

---

### 2.2 BSE Official Disclosures & Filings (via BSE Self Data Feed)

| Field | Assessment |
| --- | --- |
| **Available data** | Corporate announcements, financial results (XBRL/PDF), shareholding patterns, corporate governance reports, board meetings, voting results, and market data. |
| **Access method** | Public lookup for individuals; official programmatic delivery via **BSE Self Data Feed** portal (API / secure feeds / leased lines depending on tier). |
| **Historical coverage** | **Unknown / Unverified** exact API archive depth per package; multi-year filings exist on exchange portals. |
| **Update frequency** | Event-driven / quarterly for filings; batch/EOD or real-time for market data tiers. |
| **API / download availability** | Official API/feed access available after KYC, registration, and commercial agreement sign-off via `datafeed.sales@bseindia.com` (support: `datafeed@bseindia.com`). |
| **Commercial-use & redistribution** | **Restricted.** Raw exchange feeds and market data cannot be commercially redistributed or displayed on public SaaS apps without an explicit commercial data agreement. |
| **Attribution requirements** | Defined in BSE domestic/international data-feed agreements (**Unknown / Unverified** exact clause text). |
| **Storage, caching & AI restrictions** | Historical retention, non-display calculation rights, and third-party LLM processing rights are **Unknown / Unverified — Requires Licensing Approval**. |
| **Pricing / licensing** | Quote-based, separated between domestic (India) and international subscribers. No verified public self-serve pricing found. |
| **Verification status & URLs** | Verified existence of BSE Self Data Feed and contact channels via `https://www.bseindia.com`. Exact contract terms and pricing **Unverified**. |

---

### 2.3 Company Investor-Relations (IR) Websites & Annual Reports

| Field | Assessment |
| --- | --- |
| **Available data** | Primary statutory annual reports, audited standalone and consolidated financial statements, quarterly results, investor presentations, and management commentary. |
| **Access method** | Direct public downloads from each listed company's IR page (manual/low-volume review during research). Do **not** ignore `robots.txt` or bypass anti-bot protections. |
| **Historical coverage** | Typically 5–10+ years of annual reports depending on company IR archives (**varies per issuer**). |
| **Update frequency** | Quarterly (results/presentations) and annual (annual report). |
| **API / download availability** | PDF documents (rarely structured APIs). Requires rigorous parsing and deterministic validation. |
| **Commercial-use & redistribution** | **Nuanced — Requires Legal Approval.** Companies publish statutory disclosures for investors; extracting factual metrics and linking to the issuer's URL is lower risk than re-hosting full copyrighted PDFs or third-party formatted earnings transcripts. |
| **Attribution requirements** | Cite issuer name, report title, fiscal period, publication date, and official document URL. |
| **Storage, caching & AI restrictions** | Full-text PDF storage and sending excerpts to external LLM APIs (even with zero-training agreements) must be reviewed by counsel for copyright compliance. |
| **Pricing / licensing** | Zero direct vendor license fee for public downloads; high engineering/QA cost for accurate parsing and auditing. |
| **Verification status & URLs** | Primary source authority confirmed structurally (SEBI LODR disclosure mandate). Per-issuer website terms **Unknown / Unverified** until checked per target company. |

---

### 2.4 CMIE Prowess

| Field | Assessment |
| --- | --- |
| **Available data** | Deep standardized historical financial statements, ownership, ratios, and corporate data for 100,000+ Indian companies (both listed NSE/BSE and unlisted entities). |
| **Access method** | Institutional web query tools, Excel add-ins, and programmatic APIs (Prowess APIs). |
| **Historical coverage** | Publicly cited back to ~1989 for major Indian corporates (verify exact coverage for target universe in vendor trial). |
| **Update frequency** | Ongoing updates as filings/annual reports are processed (**exact SLA Unknown / Unverified**). |
| **API / download availability** | Yes, under institutional/enterprise contracts. |
| **Commercial-use & redistribution** | **Restricted.** Academic/institutional licenses prohibit commercial redistribution. Embedding data into an external SaaS product requires a specialized enterprise redistribution agreement. |
| **Attribution requirements** | Defined in CMIE contract (**Unknown / Unverified**). |
| **Storage, caching & AI restrictions** | Tightly governed; persistence after termination and third-party AI/LLM processing rights are **Unknown / Unverified — Requires Vendor Confirmation**. |
| **Pricing / licensing** | Quote-based institutional sales; no public self-serve commercial pricing. |
| **Verification status & URLs** | Product scope and redistribution constraints documented across institutional references (CMIE: `https://www.cmie.com`). Exact current commercial API pricing **Unverified**. |

---

### 2.5 LSEG (formerly Refinitiv) Data Platform APIs

| Field | Assessment |
| --- | --- |
| **Available data** | Institutional global + Indian equity fundamentals, consensus estimates, ownership, ESG, corporate actions, and EOD/real-time pricing. |
| **Access method** | Cloud REST APIs (LSEG Data Platform), SFTP bulk feeds, Snowflake data shares, enterprise SDKs. |
| **Historical coverage** | Extensive institutional history (exact depth depends on licensed dataset package). |
| **Update frequency** | Real-time to EOD/event-driven depending on feed tier. |
| **API / download availability** | Full enterprise API suite. |
| **Commercial-use & redistribution** | **Contract-Gated.** Strictly structured around entitlements (user seats, display vs. non-display, internal vs. external redistribution). |
| **Attribution requirements** | Strict contractual attribution & copyright notices (**Unknown / Unverified** exact text). |
| **Storage, caching & AI restrictions** | Explicitly policed per license tier; AI/LLM grounding rights typically require dedicated enterprise riders (**Requires Legal & Vendor Approval**). |
| **Pricing / licensing** | High-ticket enterprise contracts (quote-based; generally prohibitive for early MVP stage). |
| **Verification status & URLs** | Confirmed via `https://www.lseg.com`. Exact Indian-equity SaaS redistribution pricing **Unverified**. |

---

### 2.6 Authorized Domestic EOD / Third-Party Developer Financial APIs

| Field | Assessment |
| --- | --- |
| **Available data** | Typically listed NSE/BSE EOD prices, corporate actions, and/or standardized fundamentals depending on vendor. |
| **Access method** | REST APIs (JSON/CSV), batch downloads, or webhooks. |
| **Historical coverage** | Varies widely by vendor (often 5–15+ years for listed equities; rarely matches CMIE's pre-digitization or unlisted archive). |
| **Update frequency** | Daily EOD / quarterly fundamentals. |
| **API / download availability** | Yes — developer-friendly tiers. |
| **Commercial-use & redistribution** | **Must Verify Per Vendor.** Even self-serve "commercial" API plans often prohibit redistributing raw data to SaaS end users without a separate downstream redistribution add-on or exchange sub-license. |
| **Attribution requirements** | Vendor-specific and exchange pass-through notices (**Unknown / Unverified** until contract review). |
| **Storage, caching & AI restrictions** | Must confirm explicit rights for PostgreSQL archiving, non-display calculations, and external LLM API usage. |
| **Pricing / licensing** | Tiered SaaS subscriptions or API credit bundles (often lower barrier than LSEG/CMIE). **No specific vendor is approved or recommended yet.** |
| **Verification status & URLs** | Category evaluated conceptually. Candidate vendor shortlist requires formal SLA, accuracy, and legal contract review before integration. |

---

## 3. Summary Decision Matrix

| Source | Primary Authority | Structured API | Public Redistribution Status | MVP Suitability |
| --- | --- | --- | --- | --- |
| NSE Disclosures / NDAL | Very High | Via NDAL license | Restricted without agreement | Target via authorized license/vendor |
| BSE Disclosures / Self Data Feed | Very High | Via Self Data Feed | Restricted without agreement | Target via authorized license/vendor |
| Company IR / Annual Reports | Very High (Ground Truth) | No (PDFs) | Review PDF/transcript re-hosting | Suitable for manual verification & citations |
| CMIE Prowess | High | Enterprise API | Prohibited without redistribution tier | Likely too expensive for early MVP |
| LSEG Data Platform | High | Enterprise API | Strict entitlement licensing | Post-seed / growth stage |
| Authorized EOD / Developer APIs | Medium–High | REST / JSON | Verify SaaS redistribution & AI clauses | Best candidate to shortlist for beta |

---

## 4. Open Decisions Requiring Legal or Licensing Approval

1. **Issuer IR Citation Policy:** Confirm legal boundaries for storing short excerpts from official annual reports/presentations and linking back to official URLs.
2. **Exchange Licensing Path:** Decide between contracting directly with NDAL/BSE vs. sourcing through an authorized downstream data vendor covering commercial SaaS display.
3. **AI / LLM Processing Rights:** Confirm in writing whether licensed vendor datasets may be supplied as context to external LLM APIs (zero-data-retention / no-model-training contracts).
4. **Historical Retention After Termination:** Clarify whether NEXORA may retain derived metrics and historical snapshots if a vendor contract ends.
5. **Attribution Copy:** Finalize mandatory exchange/vendor attribution and data-delay disclosures in the UI.
6. **Current Task 003A Posture:** **No unapproved live data provider is connected.** Tests use explicitly labeled `synthetic_test_fixture` inputs only.
