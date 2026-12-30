"""Pure deterministic validation rules for financial statements and cross-statement checks.

Never mutates or silently corrects reported financial values.
"""

from datetime import timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from app.financial.exceptions import UnitScaleError
from app.financial.line_items import normalize_unit_scale, resolve_line_item
from app.financial.schemas import StatementSnapshot
from app.ingestion.validation import MAX_FISCAL_YEAR, MIN_FISCAL_YEAR, SUPPORTED_CURRENCIES
from app.models.enums import LicensingStatus, StatementType
from app.quality.schemas import (
    CheckSeverity,
    SourceMetadata,
    ValidationCheckResult,
    ValidationStatus,
    ValidationTolerances,
)

ZERO = Decimal("0")

_EXTRA_ALIASES: dict[str, tuple[str, ...]] = {
    "total_liabilities": ("total_liabilities", "liabilities"),
    "investing_cash_flow": (
        "investing_cash_flow",
        "cash_flow_from_investing_activities",
        "net_cash_from_investing_activities",
        "cfi",
    ),
    "financing_cash_flow": (
        "financing_cash_flow",
        "cash_flow_from_financing_activities",
        "net_cash_from_financing_activities",
        "cff",
    ),
    "net_change_in_cash": (
        "net_change_in_cash",
        "net_increase_decrease_in_cash",
        "change_in_cash",
    ),
    "cash_and_equivalents": (
        "cash_and_equivalents",
        "cash_and_cash_equivalents",
        "cash",
    ),
}


def _resolve_any(line_items: dict[str, Any], key: str) -> tuple[Decimal | None, str | None]:
    if key in _EXTRA_ALIASES:
        normalized = {k.strip().lower(): (k, v) for k, v in line_items.items()}
        for alias in _EXTRA_ALIASES[key]:
            match = normalized.get(alias)
            if match is None:
                continue
            raw_k, raw_v = match
            if raw_v is None or isinstance(raw_v, bool):
                return None, raw_k
            if isinstance(raw_v, float):
                return None, raw_k
            try:
                parsed = raw_v if isinstance(raw_v, Decimal) else Decimal(str(raw_v).strip())
            except (InvalidOperation, ValueError):
                return None, raw_k
            return (parsed if parsed.is_finite() else None), raw_k
        return None, None
    try:
        return resolve_line_item(line_items, key)
    except TypeError:
        return None, None


def _check_base(stmt: StatementSnapshot, check_id: str) -> dict[str, Any]:
    return {
        "check_id": check_id,
        "statement_ids": [stmt.id],
        "fiscal_year": stmt.fiscal_year,
        "fiscal_quarter": stmt.fiscal_quarter,
        "reporting_basis": stmt.reporting_basis,
    }


def validate_general_statement(
    stmt: StatementSnapshot,
    source_meta: SourceMetadata | None = None,
) -> list[ValidationCheckResult]:
    """Run general data-quality checks on a single statement snapshot."""
    checks: list[ValidationCheckResult] = []

    # 1. Duplicate/conflicting keys after case/whitespace normalization.
    seen: dict[str, list[tuple[str, Any]]] = {}
    for raw_k, raw_v in stmt.line_items.items():
        norm_k = raw_k.strip().lower()
        seen.setdefault(norm_k, []).append((raw_k, raw_v))
    conflicts = [k for k, vals in seen.items() if len(vals) > 1]
    if conflicts:
        has_diff = any(len({str(v) for _, v in seen[k]}) > 1 for k in conflicts)
        checks.append(
            ValidationCheckResult(
                **_check_base(stmt, "GEN_DUPLICATE_LINE_ITEMS"),
                status=ValidationStatus.FAIL if has_diff else ValidationStatus.WARNING,
                severity=CheckSeverity.ERROR if has_diff else CheckSeverity.WARNING,
                message=f"Duplicate normalized line-item keys detected: {', '.join(conflicts)}.",
                line_items=conflicts,
            )
        )

    # 2. Fiscal period & duration validity.
    period_errors: list[str] = []
    if not (MIN_FISCAL_YEAR <= stmt.fiscal_year <= MAX_FISCAL_YEAR):
        period_errors.append(f"fiscal_year {stmt.fiscal_year} out of range")
    if stmt.fiscal_quarter is not None and not (1 <= stmt.fiscal_quarter <= 4):
        period_errors.append(f"fiscal_quarter {stmt.fiscal_quarter} out of range")
    if stmt.period_end < stmt.period_start:
        period_errors.append("period_end precedes period_start")
    if period_errors:
        checks.append(
            ValidationCheckResult(
                **_check_base(stmt, "GEN_FISCAL_PERIOD_VALID"),
                status=ValidationStatus.FAIL,
                severity=CheckSeverity.ERROR,
                message=f"Invalid fiscal period: {'; '.join(period_errors)}.",
            )
        )
    elif stmt.fiscal_quarter is not None:
        days = (stmt.period_end - stmt.period_start).days + 1
        if not (60 <= days <= 120):
            checks.append(
                ValidationCheckResult(
                    **_check_base(stmt, "GEN_QUARTER_DURATION"),
                    status=ValidationStatus.WARNING,
                    severity=CheckSeverity.WARNING,
                    message=(
                        f"Quarterly statement spans {days} days; expected discrete quarter "
                        "(60–120 days). Verify cumulative vs. discrete reporting."
                    ),
                    actual_value=Decimal(days),
                )
            )

    # 3. Supported currency.
    if stmt.currency.upper() not in SUPPORTED_CURRENCIES:
        checks.append(
            ValidationCheckResult(
                **_check_base(stmt, "GEN_CURRENCY_SUPPORTED"),
                status=ValidationStatus.FAIL,
                severity=CheckSeverity.ERROR,
                message=f"Unsupported currency '{stmt.currency}'.",
            )
        )

    # 4. Non-finite or binary float values inside line_items.
    bad_items: list[str] = []
    for k, v in stmt.line_items.items():
        if v is None or isinstance(v, bool):
            continue
        if isinstance(v, float):
            bad_items.append(k)
            continue
        try:
            dec = v if isinstance(v, Decimal) else Decimal(str(v).strip())
            if not dec.is_finite():
                bad_items.append(k)
        except (InvalidOperation, ValueError):
            bad_items.append(k)
    if bad_items:
        checks.append(
            ValidationCheckResult(
                **_check_base(stmt, "GEN_NON_FINITE_VALUES"),
                status=ValidationStatus.FAIL,
                severity=CheckSeverity.ERROR,
                message=f"Invalid, float, or non-finite values in: {', '.join(bad_items)}.",
                line_items=bad_items,
            )
        )

    # 5. Provenance completeness & licensing status.
    if source_meta is None:
        checks.append(
            ValidationCheckResult(
                **_check_base(stmt, "GEN_PROVENANCE_COMPLETE"),
                status=ValidationStatus.WARNING,
                severity=CheckSeverity.WARNING,
                message="Source provenance metadata was not provided for validation.",
            )
        )
    else:
        issues: list[str] = []
        if not source_meta.provider_name.strip():
            issues.append("missing provider_name")
        if not source_meta.source_url and not source_meta.document_reference:
            issues.append("missing source_url and document_reference")
        if source_meta.licensing_status == LicensingStatus.PENDING_REVIEW:
            issues.append("licensing_status is pending_review")
        if issues:
            checks.append(
                ValidationCheckResult(
                    **_check_base(stmt, "GEN_PROVENANCE_COMPLETE"),
                    status=ValidationStatus.WARNING,
                    severity=CheckSeverity.WARNING,
                    message=f"Provenance review needed: {', '.join(issues)}.",
                )
            )
        else:
            checks.append(
                ValidationCheckResult(
                    **_check_base(stmt, "GEN_PROVENANCE_COMPLETE"),
                    status=ValidationStatus.PASS,
                    severity=CheckSeverity.INFO,
                    message="Source provenance metadata is complete.",
                )
            )

    return checks


def validate_balance_sheet(
    stmt: StatementSnapshot,
    tolerances: ValidationTolerances,
) -> list[ValidationCheckResult]:
    """Validate balance-sheet accounting identity and key component sanity."""
    checks: list[ValidationCheckResult] = []
    assets, assets_alias = _resolve_any(stmt.line_items, "total_assets")
    liabilities, liab_alias = _resolve_any(stmt.line_items, "total_liabilities")
    equity, eq_alias = _resolve_any(stmt.line_items, "total_equity")

    missing = [
        name
        for name, val in (
            ("total_assets", assets),
            ("total_liabilities", liabilities),
            ("total_equity", equity),
        )
        if val is None
    ]
    if missing:
        checks.append(
            ValidationCheckResult(
                **_check_base(stmt, "BS_REQUIRED_COMPONENTS"),
                status=ValidationStatus.WARNING,
                severity=CheckSeverity.WARNING,
                message=f"Missing balance-sheet component(s): {', '.join(missing)}.",
                line_items=missing,
            )
        )
    else:
        assert assets is not None and liabilities is not None and equity is not None
        expected = liabilities + equity
        diff = abs(assets - expected)
        tol = tolerances.effective_tolerance(expected)
        balanced = diff <= tol
        checks.append(
            ValidationCheckResult(
                **_check_base(stmt, "BS_ACCOUNTING_IDENTITY"),
                status=ValidationStatus.PASS if balanced else ValidationStatus.FAIL,
                severity=CheckSeverity.INFO if balanced else CheckSeverity.ERROR,
                message=(
                    "Balance sheet balances within tolerance."
                    if balanced
                    else f"Balance sheet mismatch: assets ({assets}) != liabilities + equity "
                    f"({expected}), difference {diff} exceeds tolerance {tol}."
                ),
                line_items=[x for x in (assets_alias, liab_alias, eq_alias) if x],
                actual_value=assets,
                expected_value=expected,
                tolerance_used=tol,
            )
        )

    if assets is not None and assets < ZERO:
        checks.append(
            ValidationCheckResult(
                **_check_base(stmt, "BS_NEGATIVE_ASSETS"),
                status=ValidationStatus.FAIL,
                severity=CheckSeverity.ERROR,
                message=f"Total assets ({assets}) is negative; verify sign convention or source.",
                line_items=[assets_alias] if assets_alias else ["total_assets"],
                actual_value=assets,
            )
        )
    if equity is not None and equity < ZERO:
        checks.append(
            ValidationCheckResult(
                **_check_base(stmt, "BS_NEGATIVE_EQUITY"),
                status=ValidationStatus.WARNING,
                severity=CheckSeverity.WARNING,
                message=(
                    f"Total equity ({equity}) is negative. This may reflect legitimate "
                    "accumulated losses and is not rejected."
                ),
                line_items=[eq_alias] if eq_alias else ["total_equity"],
                actual_value=equity,
            )
        )
    return checks


def validate_income_statement(
    stmt: StatementSnapshot,
    tolerances: ValidationTolerances,
) -> list[ValidationCheckResult]:
    """Validate income-statement completeness and internal consistency."""
    checks: list[ValidationCheckResult] = []
    revenue, rev_alias = _resolve_any(stmt.line_items, "revenue")
    ebit, _ = _resolve_any(stmt.line_items, "operating_profit")
    net_profit, pat_alias = _resolve_any(stmt.line_items, "net_profit")
    gross_profit, gp_alias = _resolve_any(stmt.line_items, "gross_profit")
    cogs, cogs_alias = _resolve_any(stmt.line_items, "cost_of_goods_sold")

    missing = [
        name
        for name, val in (
            ("revenue", revenue),
            ("operating_profit", ebit),
            ("net_profit", net_profit),
        )
        if val is None
    ]
    if missing:
        checks.append(
            ValidationCheckResult(
                **_check_base(stmt, "IS_REQUIRED_COMPONENTS"),
                status=ValidationStatus.WARNING,
                severity=CheckSeverity.WARNING,
                message=f"Missing income-statement component(s): {', '.join(missing)}.",
                line_items=missing,
            )
        )

    if revenue is not None and revenue < ZERO:
        checks.append(
            ValidationCheckResult(
                **_check_base(stmt, "IS_REVENUE_SANITY"),
                status=ValidationStatus.FAIL,
                severity=CheckSeverity.ERROR,
                message=f"Revenue ({revenue}) is negative; verify sign convention.",
                line_items=[rev_alias] if rev_alias else ["revenue"],
                actual_value=revenue,
            )
        )
    elif revenue is not None and revenue == ZERO:
        checks.append(
            ValidationCheckResult(
                **_check_base(stmt, "IS_REVENUE_SANITY"),
                status=ValidationStatus.WARNING,
                severity=CheckSeverity.WARNING,
                message="Revenue is zero. Confirm whether company is pre-revenue or data missing.",
                line_items=[rev_alias] if rev_alias else ["revenue"],
                actual_value=revenue,
            )
        )

    if revenue is not None and net_profit is not None and revenue > ZERO and net_profit > revenue:
        checks.append(
            ValidationCheckResult(
                **_check_base(stmt, "IS_PROFIT_EXCEEDS_REVENUE"),
                status=ValidationStatus.WARNING,
                severity=CheckSeverity.WARNING,
                message=(
                    f"Net profit ({net_profit}) exceeds revenue ({revenue}). Verify exceptional "
                    "items or other income."
                ),
                line_items=[x for x in (pat_alias, rev_alias) if x],
                actual_value=net_profit,
                expected_value=revenue,
            )
        )

    if revenue is not None and cogs is not None and gross_profit is not None:
        expected_gp = revenue - abs(cogs)
        diff = abs(gross_profit - expected_gp)
        tol = tolerances.effective_tolerance(expected_gp)
        ok = diff <= tol
        checks.append(
            ValidationCheckResult(
                **_check_base(stmt, "IS_GROSS_PROFIT_RECONCILIATION"),
                status=ValidationStatus.PASS if ok else ValidationStatus.WARNING,
                severity=CheckSeverity.INFO if ok else CheckSeverity.WARNING,
                message=(
                    "Gross profit reconciles with revenue minus COGS within tolerance."
                    if ok
                    else f"Gross profit ({gross_profit}) differs from revenue - COGS "
                    f"({expected_gp}) by {diff} (tolerance {tol})."
                ),
                line_items=[x for x in (gp_alias, rev_alias, cogs_alias) if x],
                actual_value=gross_profit,
                expected_value=expected_gp,
                tolerance_used=tol,
            )
        )

    return checks


def validate_cash_flow(
    stmt: StatementSnapshot,
    tolerances: ValidationTolerances,
) -> list[ValidationCheckResult]:
    """Validate cash-flow reconciliation and component conventions."""
    checks: list[ValidationCheckResult] = []
    ocf, ocf_alias = _resolve_any(stmt.line_items, "operating_cash_flow")
    icf, icf_alias = _resolve_any(stmt.line_items, "investing_cash_flow")
    financing_cf, cff_alias = _resolve_any(stmt.line_items, "financing_cash_flow")
    net_change, nc_alias = _resolve_any(stmt.line_items, "net_change_in_cash")
    capex, capex_alias = _resolve_any(stmt.line_items, "capital_expenditure")

    if ocf is None:
        checks.append(
            ValidationCheckResult(
                **_check_base(stmt, "CF_REQUIRED_COMPONENTS"),
                status=ValidationStatus.WARNING,
                severity=CheckSeverity.WARNING,
                message="Missing operating_cash_flow on cash flow statement.",
                line_items=["operating_cash_flow"],
            )
        )

    if ocf is not None and icf is not None and financing_cf is not None and net_change is not None:
        expected = ocf + icf + financing_cf
        diff = abs(net_change - expected)
        tol = tolerances.effective_tolerance(expected)
        ok = diff <= tol
        checks.append(
            ValidationCheckResult(
                **_check_base(stmt, "CF_RECONCILIATION"),
                status=ValidationStatus.PASS if ok else ValidationStatus.FAIL,
                severity=CheckSeverity.INFO if ok else CheckSeverity.ERROR,
                message=(
                    "Cash flow components reconcile to reported net change in cash."
                    if ok
                    else f"Cash flow mismatch: net change ({net_change}) != OCF+ICF+CFF "
                    f"({expected}), difference {diff} exceeds tolerance {tol}."
                ),
                line_items=[x for x in (ocf_alias, icf_alias, cff_alias, nc_alias) if x],
                actual_value=net_change,
                expected_value=expected,
                tolerance_used=tol,
            )
        )
    else:
        missing = [
            name
            for name, val in (
                ("operating_cash_flow", ocf),
                ("investing_cash_flow", icf),
                ("financing_cash_flow", financing_cf),
                ("net_change_in_cash", net_change),
            )
            if val is None
        ]
        checks.append(
            ValidationCheckResult(
                **_check_base(stmt, "CF_RECONCILIATION"),
                status=ValidationStatus.WARNING,
                severity=CheckSeverity.WARNING,
                message=(f"Cash flow reconciliation skipped; missing: {', '.join(missing)}."),
                line_items=missing,
            )
        )

    if capex is not None and capex > ZERO:
        checks.append(
            ValidationCheckResult(
                **_check_base(stmt, "CF_CAPEX_SIGN_CONVENTION"),
                status=ValidationStatus.WARNING,
                severity=CheckSeverity.WARNING,
                message=(
                    f"capital_expenditure ({capex}) is reported as a positive magnitude; "
                    "confirm cash-outflow sign convention (not auto-corrected)."
                ),
                line_items=[capex_alias] if capex_alias else ["capital_expenditure"],
                actual_value=capex,
            )
        )

    return checks


def validate_cross_statement(
    statements: list[StatementSnapshot],
    tolerances: ValidationTolerances,
) -> list[ValidationCheckResult]:
    """Validate currency, unit scale, net income, and cash-balance consistency."""
    checks: list[ValidationCheckResult] = []
    if len(statements) < 2:
        return checks

    currencies = sorted({s.currency.upper() for s in statements})
    if len(currencies) > 1:
        checks.append(
            ValidationCheckResult(
                check_id="XS_CURRENCY_CONSISTENCY",
                status=ValidationStatus.FAIL,
                severity=CheckSeverity.ERROR,
                message=f"Mixed currencies detected across statements: {', '.join(currencies)}.",
                statement_ids=[s.id for s in statements],
                reporting_basis=statements[0].reporting_basis,
            )
        )

    scales = sorted({s.unit_scale.value for s in statements})
    if len(scales) > 1:
        checks.append(
            ValidationCheckResult(
                check_id="XS_UNIT_SCALE_CONSISTENCY",
                status=ValidationStatus.WARNING,
                severity=CheckSeverity.WARNING,
                message=(
                    f"Mixed unit scales across statements: {', '.join(scales)}. "
                    "Normalization is required before cross-statement comparison."
                ),
                statement_ids=[s.id for s in statements],
                reporting_basis=statements[0].reporting_basis,
            )
        )

    by_period_type: dict[tuple[int, int | None, StatementType], StatementSnapshot] = {}
    bs_by_end = {}
    for s in statements:
        by_period_type[(s.fiscal_year, s.fiscal_quarter, s.statement_type)] = s
        if s.statement_type == StatementType.BALANCE_SHEET:
            bs_by_end[s.period_end] = s

    # Net income comparison between Income Statement and Cash Flow statement.
    periods = sorted({(s.fiscal_year, s.fiscal_quarter) for s in statements})
    for fy, fq in periods:
        inc = by_period_type.get((fy, fq, StatementType.INCOME_STATEMENT))
        cf = by_period_type.get((fy, fq, StatementType.CASH_FLOW))
        if inc is None or cf is None:
            continue
        is_pat, is_alias = _resolve_any(inc.line_items, "net_profit")
        cf_pat, cf_alias = _resolve_any(cf.line_items, "net_profit")
        if is_pat is None or cf_pat is None:
            continue
        if inc.currency.upper() != cf.currency.upper():
            continue
        try:
            cf_pat_norm = normalize_unit_scale(cf_pat, cf.unit_scale, inc.unit_scale, inc.currency)
        except UnitScaleError:
            continue
        diff = abs(is_pat - cf_pat_norm)
        tol = tolerances.effective_tolerance(is_pat)
        ok = diff <= tol
        checks.append(
            ValidationCheckResult(
                check_id="XS_NET_INCOME_MATCH",
                status=ValidationStatus.PASS if ok else ValidationStatus.FAIL,
                severity=CheckSeverity.INFO if ok else CheckSeverity.ERROR,
                message=(
                    "Income statement and cash flow net profit match within tolerance."
                    if ok
                    else f"Net profit mismatch between IS ({is_pat}) and CF ({cf_pat_norm}), "
                    f"difference {diff} exceeds tolerance {tol}."
                ),
                statement_ids=[inc.id, cf.id],
                line_items=[x for x in (is_alias, cf_alias) if x],
                actual_value=cf_pat_norm,
                expected_value=is_pat,
                tolerance_used=tol,
                fiscal_year=fy,
                fiscal_quarter=fq,
                reporting_basis=inc.reporting_basis,
            )
        )

        # Cash balance reconciliation: opening cash + net_change_in_cash ≈ closing cash.
        closing_bs = bs_by_end.get(cf.period_end)
        opening_bs = bs_by_end.get(cf.period_start - timedelta(days=1))
        if closing_bs is None or opening_bs is None:
            continue
        open_cash, _ = _resolve_any(opening_bs.line_items, "cash_and_equivalents")
        close_cash, _ = _resolve_any(closing_bs.line_items, "cash_and_equivalents")
        net_change, _ = _resolve_any(cf.line_items, "net_change_in_cash")
        if open_cash is None or close_cash is None or net_change is None:
            continue
        if len({opening_bs.currency.upper(), closing_bs.currency.upper(), cf.currency.upper()}) > 1:
            continue
        try:
            open_norm = normalize_unit_scale(
                open_cash, opening_bs.unit_scale, closing_bs.unit_scale, closing_bs.currency
            )
            nc_norm = normalize_unit_scale(
                net_change, cf.unit_scale, closing_bs.unit_scale, closing_bs.currency
            )
        except UnitScaleError:
            continue
        expected_close = open_norm + nc_norm
        c_diff = abs(close_cash - expected_close)
        c_tol = tolerances.effective_tolerance(expected_close)
        c_ok = c_diff <= c_tol
        checks.append(
            ValidationCheckResult(
                check_id="XS_CASH_BALANCE_RECONCILIATION",
                status=ValidationStatus.PASS if c_ok else ValidationStatus.FAIL,
                severity=CheckSeverity.INFO if c_ok else CheckSeverity.ERROR,
                message=(
                    "Opening cash + net change reconciles to closing cash balance."
                    if c_ok
                    else f"Closing cash ({close_cash}) != opening cash + net change "
                    f"({expected_close}), difference {c_diff} exceeds tolerance {c_tol}."
                ),
                statement_ids=[opening_bs.id, closing_bs.id, cf.id],
                line_items=["cash_and_equivalents", "net_change_in_cash"],
                actual_value=close_cash,
                expected_value=expected_close,
                tolerance_used=c_tol,
                fiscal_year=fy,
                fiscal_quarter=fq,
                reporting_basis=closing_bs.reporting_basis,
            )
        )

    return checks
