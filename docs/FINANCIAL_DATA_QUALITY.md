# Financial Data Quality & Validation Framework — NEXORA

| Field | Value |
| --- | --- |
| **Document Status** | v1.0 — Task 003C |
| **Rule Version** | `data_quality_v1` |
| **Module Path** | `apps/api/app/quality/` |
| **Endpoint** | `GET /api/v1/companies/{company_id}/quality` (read-only) |

---

## 1. Architecture & Principles

NEXORA's data-quality framework is **deterministic, pure Python (`Decimal`), and LLM-independent**. It audits stored `FinancialStatement` snapshots **without ever modifying or auto-correcting source values**.

Reused foundations (no duplication):
- `StatementSnapshot` and line-item/unit normalization from `app/financial/`
- Period bounds and currency allowlist from `app/ingestion/validation.py`
- Canonical enums (`ReportingBasis`, `StatementType`, `UnitScale`, `LicensingStatus`, `VerificationStatus`) from `app/models/enums.py`

---

## 2. Severity Levels & Roll-Up Status

| Check Status | Severity | Meaning |
| --- | --- | --- |
| `pass` | `info` | Reconciled or complete within configured tolerance |
| `warning` | `warning` | Missing optional/reconciliation component, legitimate anomaly (e.g., negative equity), mixed unit scales, or incomplete provenance |
| `fail` | `error` | Structural/accounting violation (unbalanced balance sheet, negative assets/revenue, cash flow mismatch, conflicting duplicates, non-finite values, mixed currencies) |

**Overall report status:**
- `fail` if any check has status `fail`
- `warning` if no check failed and at least one has status `warning`
- `pass` otherwise

---

## 3. Tolerance Configuration

Configured via `ValidationTolerances`:
- `absolute_tolerance` (default: `Decimal("1.00")`)
- `relative_tolerance_pct` (default: `Decimal("0.50")`%)

Effective tolerance for an expected value:
`effective_tolerance = max(absolute_tolerance, |expected| × relative_tolerance_pct / 100)`

---

## 4. Validation Rules (`data_quality_v1`)

### A. Balance Sheet
- `BS_REQUIRED_COMPONENTS` — Warns when `total_assets`, `total_liabilities`, or `total_equity` is missing.
- `BS_ACCOUNTING_IDENTITY` — Checks `total_assets ≈ total_liabilities + total_equity` within tolerance (`fail` if exceeded).
- `BS_NEGATIVE_ASSETS` — Fails on negative `total_assets`.
- `BS_NEGATIVE_EQUITY` — Warns (does **not** fail) on negative `total_equity` to allow legitimate accumulated losses.

### B. Income Statement
- `IS_REQUIRED_COMPONENTS` — Warns when `revenue`, `operating_profit`, or `net_profit` is missing.
- `IS_REVENUE_SANITY` — Fails on negative `revenue`; warns on zero `revenue`.
- `IS_PROFIT_EXCEEDS_REVENUE` — Warns when `net_profit > revenue` (possible exceptional/other income).
- `IS_GROSS_PROFIT_RECONCILIATION` — When `revenue`, `cost_of_goods_sold`, and `gross_profit` are all present, checks `gross_profit ≈ revenue - abs(cost_of_goods_sold)`.

### C. Cash Flow Statement
- `CF_REQUIRED_COMPONENTS` — Warns when `operating_cash_flow` is missing.
- `CF_RECONCILIATION` — When `OCF`, `ICF`, `CFF` (Financing Cash Flow), and `net_change_in_cash` exist, checks `OCF + ICF + CFF ≈ net_change_in_cash` (`fail` if exceeded; `warning` if components missing).
- `CF_CAPEX_SIGN_CONVENTION` — Warns when `capital_expenditure` is reported positive (never auto-corrected).

### D. Cross-Statement
- `XS_CURRENCY_CONSISTENCY` — Fails if statements for the same company/basis mix currencies.
- `XS_UNIT_SCALE_CONSISTENCY` — Warns if statements use mixed unit scales (normalization required).
- `XS_NET_INCOME_MATCH` — Compares IS `net_profit` vs. CF `net_profit` when both exist (with unit normalization).
- `XS_CASH_BALANCE_RECONCILIATION` — Checks `opening cash + net_change_in_cash ≈ closing cash` when opening BS, closing BS, and CF exist.

### E. General Data Quality
- `GEN_DUPLICATE_LINE_ITEMS` — Detects keys colliding after case/whitespace trimming (`fail` if values differ, `warning` if identical).
- `GEN_FISCAL_PERIOD_VALID` — Fails on invalid fiscal year/quarter or reversed dates.
- `GEN_QUARTER_DURATION` — Warns if a quarterly statement falls outside `60–120` days.
- `GEN_CURRENCY_SUPPORTED` — Fails on currencies outside `SUPPORTED_CURRENCIES`.
- `GEN_NON_FINITE_VALUES` — Fails on binary floats, non-numeric strings, `NaN`, or `Infinity`.
- `GEN_PROVENANCE_COMPLETE` — Warns on missing provenance, missing URL/document reference, or `licensing_status = pending_review`.

---

## 5. Persistence Decision

**Deferred intentionally (no new Alembic migration in Task 003C).**

Validation is currently pure, deterministic, and fast over the 20–50 company MVP universe. Adding a `validation_results` table before automated batch ingestion jobs exist would introduce premature schema complexity. When scheduled ingestion pipelines are introduced in a later milestone, historical `ValidationReport` snapshots should be persisted with `rule_version`, `validated_at`, `overall_status`, and immutable `checks` JSONB without overwriting prior runs.

---

## 6. Known Limitations

- Non-financial corporate issuers only (banks, NBFCs, and insurers require sector-specific accounting rules).
- `IS_GROSS_PROFIT_RECONCILIATION` assumes `cost_of_goods_sold` is presented as a single line without separate inventory-change adjustments.
- `CF_RECONCILIATION` does not yet account for FX translation adjustments on cash balances when disclosed on a separate line.
- Live PostgreSQL 16 verification remains unexecuted until Docker/`psql` is available.
