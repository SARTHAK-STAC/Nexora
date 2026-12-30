# Financial Calculation Engine — NEXORA

| Field | Value |
| --- | --- |
| **Document Status** | v1.0 — Task 003B |
| **Formula Version** | `financial_engine_v1` |
| **Module Path** | `apps/api/app/financial/` |
| **Precision Engine** | Python `decimal.Decimal` (no binary floats anywhere) |

---

## 1. Core Principle

The deterministic calculation engine is the **sole source of truth** for numerical financial metrics in NEXORA. LLMs must never calculate financial ratios or growth rates.

Every output is either:
- `calculated` — backed by exact `Decimal` computation, source statement IDs, matched line-item aliases, reporting basis, fiscal period, `formula_version`, and `calculated_at` timestamp.
- `unavailable` — accompanied by an explicit `UnavailableReason` enum and human-readable detail.

---

## 2. Rounding & Unit Policy

- **Intermediate Arithmetic:** Full Python `Decimal` precision is retained throughout all steps.
- **Final Output / Storage:** Quantized to **6 decimal places** using `ROUND_HALF_UP` (`Decimal("0.000001")`) to align with PostgreSQL `NUMERIC(24, 6)`.
- **Percentage Metrics (`UnitScale.PERCENT`):** Stored in percentage points (e.g., `25.000000` represents `25%`).
- **Ratio Metrics (`UnitScale.RATIO`):** Stored as raw multiples (e.g., `0.500000` represents `0.5x`).
- **Monetary Metrics:** Preserved in the target cash-flow statement's currency and unit scale (e.g., `INR_CRORE`).
- **Binary Floats Rejected:** `resolve_line_item()` raises `TypeError` if a binary `float` is passed directly.

---

## 3. Supported Metrics & Formulas

### Growth Metrics (`PERCENT`)
| Metric Key | Formula | Required Inputs |
| --- | --- | --- |
| `revenue_growth_yoy` | `((Rev_t - Rev_{t-1y}) / Rev_{t-1y}) × 100` | `revenue` in current & matching prior-year period |
| `revenue_growth_qoq` | `((Rev_q - Rev_{q-1q}) / Rev_{q-1q}) × 100` | `revenue` in current & preceding quarter (quarterly only) |
| `net_profit_growth_yoy` | `((PAT_t - PAT_{t-1y}) / PAT_{t-1y}) × 100` | `net_profit` in current & matching prior-year period |
| `eps_growth_yoy` | `((EPS_t - EPS_{t-1y}) / EPS_{t-1y}) × 100` | `eps` in current & matching prior-year period |

### Profitability Metrics (`PERCENT`)
| Metric Key | Formula | Required Inputs |
| --- | --- | --- |
| `gross_profit_margin` | `(Gross Profit / Revenue) × 100` | `revenue` and (`gross_profit` OR `cost_of_goods_sold`) |
| `operating_profit_margin` | `(Operating Profit / Revenue) × 100` | `operating_profit` (`ebit`) and `revenue` |
| `net_profit_margin` | `(Net Profit / Revenue) × 100` | `net_profit` and `revenue` |
| `roe` | `(Net Profit / Avg Equity) × 100` | `net_profit`, opening & closing `total_equity` |
| `roce` | `(EBIT / Avg Capital Employed) × 100` | `operating_profit`, opening & closing `total_assets` & `current_liabilities` |

*Capital Employed* = `total_assets - current_liabilities`.  
*Average Balance* = `(opening_balance + closing_balance) / 2`.  
**Closing balances are never silently substituted when opening balances are unavailable.**

### Leverage Metrics (`RATIO`)
| Metric Key | Formula | Required Inputs |
| --- | --- | --- |
| `debt_to_equity` | `Total Debt / Total Equity` | `total_debt` and `total_equity` |

### Cash Flow Metrics
| Metric Key | Unit | Formula | Required Inputs |
| --- | --- | --- | --- |
| `operating_cash_flow` | Monetary | Reported exact value | `operating_cash_flow` |
| `free_cash_flow` | Monetary | `OCF - abs(CapEx)` | `operating_cash_flow` and `capital_expenditure` |
| `ocf_to_net_profit` | `RATIO` | `Operating Cash Flow / Net Profit` | `operating_cash_flow` and `net_profit` |

*Note on CapEx sign:* Some issuers report capital expenditure as a negative cash outflow and others as a positive magnitude. Using `abs(capital_expenditure)` normalizes both conventions; if `capital_expenditure` is missing, FCF returns `unavailable` (`missing_input`).

---

## 4. Canonical Line-Item Aliases (`line_items.py`)

Only exact accounting equivalents are mapped (case-insensitive). Unrelated concepts (e.g., `total_income` vs. `revenue_from_operations`, or `PBT` vs. `EBIT`) are **never** silently substituted.

| Canonical Key | Accepted Aliases (priority order) |
| --- | --- |
| `revenue` | `revenue`, `revenue_from_operations`, `net_sales`, `sales`, `operating_revenue` |
| `gross_profit` | `gross_profit` |
| `cost_of_goods_sold` | `cost_of_goods_sold`, `cogs`, `cost_of_materials_consumed` |
| `operating_profit` | `operating_profit`, `ebit` |
| `net_profit` | `net_profit`, `pat`, `profit_after_tax`, `profit_for_the_period` |
| `eps` | `eps_diluted`, `diluted_eps`, `eps_basic`, `basic_eps`, `eps` |
| `total_equity` | `total_equity`, `shareholders_equity`, `total_shareholders_equity`, `net_worth` |
| `total_debt` | `total_debt`, `total_borrowings`, `borrowings` |
| `total_assets` | `total_assets` |
| `current_liabilities` | `current_liabilities`, `total_current_liabilities` |
| `operating_cash_flow` | `operating_cash_flow`, `cash_flow_from_operations`, `net_cash_from_operating_activities`, `cfo` |
| `capital_expenditure` | `capital_expenditure`, `capex`, `purchase_of_ppe`, `additions_to_ppe` |

---

## 5. Missing-Data, Zero, and Negative-Value Rules

- **`None` vs. `0`:** Missing values stay `None` and trigger `missing_input`—never coerced to `0`.
- **Zero Denominators:** Always return `unavailable` with `zero_denominator`.
- **Negative Denominators:** Margins, D/E, ROE, and ROCE return `unavailable` with `negative_denominator` when their denominator is negative. `ocf_to_net_profit` is mathematically defined for negative net profit and returns the exact ratio with an explicit interpretation warning.
- **Discrete Quarter Guard:** Quarterly YoY and QoQ comparisons verify that both statements span a discrete quarter (`60–120` days); cumulative 6M/9M YTD statements emit `period_mismatch`.
- **Growth Sign Changes:** If either the current or prior value is negative (e.g., loss-to-profit turnaround or widening loss), growth percentage returns `unavailable` with `sign_change` rather than a misleading percentage.

---

## 6. Period, Basis, Revision, Currency & Unit Rules

- **Revision Filtering:** Only `is_latest = True` statements are consumed; superseded revisions are ignored.
- **Standalone vs. Consolidated:** Calculations strictly require one `ReportingBasis` at a time. Mixing raises `BasisMismatchError`.
- **Annual vs. Quarterly:** YoY comparisons match `(fiscal_year - 1, fiscal_quarter)` (so annual compares only to annual, Q2 only to prior-year Q2). QoQ is computed only for quarterly statements (`(fy, q-1)` or `(fy-1, 4)`).
- **Currency Check:** Cross-statement formulas verify matching ISO currency codes and return `currency_mismatch` otherwise.
- **Unit Normalization:** Compatible monetary scales normalize exactly via `Decimal` multipliers (`INR_ACTUAL`, `INR_THOUSAND`, `INR_LAKH`, `INR_CRORE`; `USD_ACTUAL`, `USD_MILLION`). Incompatible pairs return `unit_scale_mismatch`.

---

## 7. Known Limitations

- Designed for **non-financial corporate issuers**; banking, NBFC, and insurance balance sheets/metrics require separate domain formulas.
- `gross_profit` fallback (`revenue - cost_of_goods_sold`) does not adjust for changes in inventories when an issuer presents COGS across separate lines.
- `capital_employed = total_assets - current_liabilities` follows the standard Indian corporate definition; company-specific leases or deferred tax nuances should be reviewed during Phase 2 issuer onboarding.
- `POST /api/v1/companies/{company_id}/calculate` is currently unauthenticated (development/internal use only until the authentication milestone is completed).
