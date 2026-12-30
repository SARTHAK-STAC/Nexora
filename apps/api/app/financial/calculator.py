"""Pure financial calculation orchestrator — decoupled from FastAPI and SQLAlchemy."""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.financial.exceptions import BasisMismatchError, UnitScaleError
from app.financial.formulas import (
    compute_debt_to_equity,
    compute_free_cash_flow,
    compute_growth_pct,
    compute_margin_pct,
    compute_ocf_to_net_profit,
    compute_return_on_average_balance_pct,
    round_metric,
)
from app.financial.line_items import normalize_unit_scale, resolve_line_item
from app.financial.schemas import (
    FORMULA_VERSION,
    CalculatedMetricResult,
    CalculationBatchResult,
    CalculationStatus,
    StatementSnapshot,
    UnavailableReason,
)
from app.models.enums import ReportingBasis, StatementType, UnitScale

PeriodKey = tuple[int, int | None]


def _prior_year_key(fy: int, fq: int | None) -> PeriodKey:
    return (fy - 1, fq)


def _prior_quarter_key(fy: int, fq: int) -> PeriodKey:
    return (fy - 1, 4) if fq == 1 else (fy, fq - 1)


def _is_discrete_quarter(stmt: StatementSnapshot) -> bool:
    """Return True when a quarterly statement spans a discrete ~3-month period (not 6M/9M YTD)."""
    if stmt.fiscal_quarter is None:
        return False
    duration_days = (stmt.period_end - stmt.period_start).days + 1
    return 60 <= duration_days <= 120


def _find_opening_balance_sheet(
    target_income: StatementSnapshot,
    balance_sheets: dict[PeriodKey, StatementSnapshot],
) -> StatementSnapshot | None:
    """Locate the exact opening balance sheet immediately preceding target_income."""
    expected_opening_end = target_income.period_start - timedelta(days=1)
    for bs in balance_sheets.values():
        if bs.period_end == expected_opening_end:
            return bs
    if target_income.fiscal_quarter is None:
        return balance_sheets.get((target_income.fiscal_year - 1, None))
    return None


def _normalized_item(
    stmt: StatementSnapshot,
    canonical_key: str,
    target_scale: UnitScale,
) -> tuple[Decimal | None, str | None]:
    raw_val, alias = resolve_line_item(stmt.line_items, canonical_key)
    if raw_val is None:
        return None, alias
    if stmt.unit_scale == target_scale:
        return raw_val, alias
    return normalize_unit_scale(raw_val, stmt.unit_scale, target_scale, stmt.currency), alias


def _capital_employed(
    bs: StatementSnapshot,
    target_scale: UnitScale,
) -> tuple[Decimal | None, dict[str, str | None]]:
    assets, assets_alias = _normalized_item(bs, "total_assets", target_scale)
    curr_liab, cl_alias = _normalized_item(bs, "current_liabilities", target_scale)
    aliases = {"total_assets": assets_alias, "current_liabilities": cl_alias}
    if assets is None or curr_liab is None:
        return None, aliases
    return assets - curr_liab, aliases


def _make_result(
    *,
    metric_key: str,
    target: StatementSnapshot,
    unit_scale: UnitScale,
    value: Decimal | None,
    reason: UnavailableReason | None,
    reason_detail: str | None,
    input_references: dict[str, object],
    currency: str | None = None,
    warnings: list[str] | None = None,
) -> CalculatedMetricResult:
    return CalculatedMetricResult(
        metric_key=metric_key,
        status=CalculationStatus.CALCULATED if value is not None else CalculationStatus.UNAVAILABLE,
        value=value,
        currency=currency,
        unit_scale=unit_scale,
        reporting_basis=target.reporting_basis,
        fiscal_year=target.fiscal_year,
        fiscal_quarter=target.fiscal_quarter,
        period_start=target.period_start,
        period_end=target.period_end,
        formula_version=FORMULA_VERSION,
        reason=reason,
        reason_detail=reason_detail,
        source_statement_id=target.id,
        source_id=target.source_id,
        warnings=warnings or [],
        input_references=input_references,
    )


def _check_currency(
    a: StatementSnapshot,
    b: StatementSnapshot,
) -> tuple[UnavailableReason | None, str | None]:
    if a.currency.upper() != b.currency.upper():
        return (
            UnavailableReason.CURRENCY_MISMATCH,
            f"Cannot compare '{a.currency}' with '{b.currency}'.",
        )
    return None, None


class FinancialCalculator:
    """Deterministic calculator for fundamental Indian equity metrics.

    Only consumes latest (`is_latest=True`) statements matching the requested
    `reporting_basis`. Never mixes standalone and consolidated data.
    """

    def calculate(
        self,
        *,
        company_id: uuid.UUID,
        reporting_basis: ReportingBasis,
        statements: Sequence[StatementSnapshot],
        fiscal_year: int | None = None,
        fiscal_quarter: int | None = None,
    ) -> CalculationBatchResult:
        """Calculate all supported metrics for a company and reporting basis."""
        eligible = self._filter_latest_basis(company_id, reporting_basis, statements)

        income_by_period: dict[PeriodKey, StatementSnapshot] = {}
        balance_by_period: dict[PeriodKey, StatementSnapshot] = {}
        cash_by_period: dict[PeriodKey, StatementSnapshot] = {}

        for stmt in eligible:
            key: PeriodKey = (stmt.fiscal_year, stmt.fiscal_quarter)
            if stmt.statement_type == StatementType.INCOME_STATEMENT:
                income_by_period[key] = stmt
            elif stmt.statement_type == StatementType.BALANCE_SHEET:
                balance_by_period[key] = stmt
            elif stmt.statement_type == StatementType.CASH_FLOW:
                cash_by_period[key] = stmt

        target_keys = self._select_target_periods(
            income_by_period, balance_by_period, cash_by_period, fiscal_year, fiscal_quarter
        )

        calculated: list[CalculatedMetricResult] = []
        unavailable: list[CalculatedMetricResult] = []

        def record(res: CalculatedMetricResult) -> None:
            if res.status == CalculationStatus.CALCULATED:
                calculated.append(res)
            else:
                unavailable.append(res)

        for key in target_keys:
            income = income_by_period.get(key)
            balance = balance_by_period.get(key)
            cash = cash_by_period.get(key)

            if income is not None:
                self._calculate_income_metrics(income, income_by_period, balance_by_period, record)
            if balance is not None:
                self._calculate_leverage_metrics(balance, record)
            if cash is not None:
                self._calculate_cash_flow_metrics(cash, income, record)

        return CalculationBatchResult(
            company_id=company_id,
            reporting_basis=reporting_basis,
            formula_version=FORMULA_VERSION,
            calculated_at=datetime.now(UTC),
            calculated=calculated,
            unavailable=unavailable,
        )

    def _filter_latest_basis(
        self,
        company_id: uuid.UUID,
        reporting_basis: ReportingBasis,
        statements: Sequence[StatementSnapshot],
    ) -> list[StatementSnapshot]:
        result: list[StatementSnapshot] = []
        for stmt in statements:
            if stmt.company_id != company_id:
                continue
            if not stmt.is_latest:
                continue
            if stmt.reporting_basis != reporting_basis:
                raise BasisMismatchError(
                    f"Statement '{stmt.id}' has basis '{stmt.reporting_basis.value}', "
                    f"expected '{reporting_basis.value}'."
                )
            result.append(stmt)
        return result

    def _select_target_periods(
        self,
        income: dict[PeriodKey, StatementSnapshot],
        balance: dict[PeriodKey, StatementSnapshot],
        cash: dict[PeriodKey, StatementSnapshot],
        fiscal_year: int | None,
        fiscal_quarter: int | None,
    ) -> list[PeriodKey]:
        all_keys = set(income) | set(balance) | set(cash)
        if fiscal_year is not None:
            filtered = [k for k in all_keys if k[0] == fiscal_year and k[1] == fiscal_quarter]
        else:
            filtered = sorted(all_keys, key=lambda k: (k[0], k[1] if k[1] is not None else 0))
        return sorted(filtered, key=lambda k: (k[0], k[1] if k[1] is not None else 0))

    def _calculate_income_metrics(
        self,
        income: StatementSnapshot,
        income_by_period: dict[PeriodKey, StatementSnapshot],
        balance_by_period: dict[PeriodKey, StatementSnapshot],
        record,  # type: ignore[no-untyped-def]
    ) -> None:
        base_scale = income.unit_scale
        curr_rev, rev_alias = _normalized_item(income, "revenue", base_scale)
        curr_pat, pat_alias = _normalized_item(income, "net_profit", base_scale)
        curr_ebit, ebit_alias = _normalized_item(income, "operating_profit", base_scale)
        curr_gp, gp_alias = _normalized_item(income, "gross_profit", base_scale)
        curr_cogs, cogs_alias = _normalized_item(income, "cost_of_goods_sold", base_scale)
        curr_eps, eps_alias = resolve_line_item(income.line_items, "eps")

        # Gross profit derivation only when revenue & COGS are both explicitly present.
        gp_source: dict[str, object] = {"statement_ids": [str(income.id)]}
        if curr_gp is not None:
            gp_source["gross_profit_alias"] = gp_alias
        elif curr_rev is not None and curr_cogs is not None:
            curr_gp = curr_rev - curr_cogs
            gp_source["derived_from"] = {"revenue": rev_alias, "cost_of_goods_sold": cogs_alias}

        # Profitability margins
        val, reason, detail = compute_margin_pct(curr_gp, curr_rev)
        record(
            _make_result(
                metric_key="gross_profit_margin",
                target=income,
                unit_scale=UnitScale.PERCENT,
                value=val,
                reason=reason,
                reason_detail=detail,
                input_references=gp_source,
            )
        )

        val, reason, detail = compute_margin_pct(curr_ebit, curr_rev)
        record(
            _make_result(
                metric_key="operating_profit_margin",
                target=income,
                unit_scale=UnitScale.PERCENT,
                value=val,
                reason=reason,
                reason_detail=detail,
                input_references={
                    "statement_ids": [str(income.id)],
                    "operating_profit_alias": ebit_alias,
                    "revenue_alias": rev_alias,
                },
            )
        )

        val, reason, detail = compute_margin_pct(curr_pat, curr_rev)
        record(
            _make_result(
                metric_key="net_profit_margin",
                target=income,
                unit_scale=UnitScale.PERCENT,
                value=val,
                reason=reason,
                reason_detail=detail,
                input_references={
                    "statement_ids": [str(income.id)],
                    "net_profit_alias": pat_alias,
                    "revenue_alias": rev_alias,
                },
            )
        )

        # YoY Growth metrics (must match annual-to-annual or discrete same quarter YoY)
        prior_yoy = income_by_period.get(_prior_year_key(income.fiscal_year, income.fiscal_quarter))
        if prior_yoy is None:
            for mk in ("revenue_growth_yoy", "net_profit_growth_yoy", "eps_growth_yoy"):
                record(
                    _make_result(
                        metric_key=mk,
                        target=income,
                        unit_scale=UnitScale.PERCENT,
                        value=None,
                        reason=UnavailableReason.MISSING_PRIOR_PERIOD,
                        reason_detail="Prior-year matching fiscal period statement is unavailable.",
                        input_references={"statement_ids": [str(income.id)]},
                    )
                )
        elif income.fiscal_quarter is not None and (
            not _is_discrete_quarter(income) or not _is_discrete_quarter(prior_yoy)
        ):
            for mk in ("revenue_growth_yoy", "net_profit_growth_yoy", "eps_growth_yoy"):
                record(
                    _make_result(
                        metric_key=mk,
                        target=income,
                        unit_scale=UnitScale.PERCENT,
                        value=None,
                        reason=UnavailableReason.PERIOD_MISMATCH,
                        reason_detail=(
                            "Cumulative (YTD) quarterly statement cannot be compared as a "
                            "discrete quarter."
                        ),
                        input_references={"statement_ids": [str(income.id), str(prior_yoy.id)]},
                    )
                )
        else:
            curr_err, curr_detail = _check_currency(income, prior_yoy)
            if curr_err is not None:
                for mk in ("revenue_growth_yoy", "net_profit_growth_yoy", "eps_growth_yoy"):
                    record(
                        _make_result(
                            metric_key=mk,
                            target=income,
                            unit_scale=UnitScale.PERCENT,
                            value=None,
                            reason=curr_err,
                            reason_detail=curr_detail,
                            input_references={
                                "statement_ids": [str(income.id), str(prior_yoy.id)],
                            },
                        )
                    )
            else:
                self._record_growth(
                    "revenue_growth_yoy", income, prior_yoy, curr_rev, "revenue", base_scale, record
                )
                self._record_growth(
                    "net_profit_growth_yoy",
                    income,
                    prior_yoy,
                    curr_pat,
                    "net_profit",
                    base_scale,
                    record,
                )
                prev_eps, prev_eps_alias = resolve_line_item(prior_yoy.line_items, "eps")
                val, reason, detail = compute_growth_pct(curr_eps, prev_eps)
                record(
                    _make_result(
                        metric_key="eps_growth_yoy",
                        target=income,
                        unit_scale=UnitScale.PERCENT,
                        value=val,
                        reason=reason,
                        reason_detail=detail,
                        input_references={
                            "statement_ids": [str(income.id), str(prior_yoy.id)],
                            "current_eps_alias": eps_alias,
                            "prior_eps_alias": prev_eps_alias,
                        },
                    )
                )

        # QoQ revenue growth (discrete quarterly statements only)
        if income.fiscal_quarter is not None:
            prior_q = income_by_period.get(
                _prior_quarter_key(income.fiscal_year, income.fiscal_quarter)
            )
            if prior_q is None:
                record(
                    _make_result(
                        metric_key="revenue_growth_qoq",
                        target=income,
                        unit_scale=UnitScale.PERCENT,
                        value=None,
                        reason=UnavailableReason.MISSING_PRIOR_PERIOD,
                        reason_detail="Preceding quarter statement is unavailable.",
                        input_references={"statement_ids": [str(income.id)]},
                    )
                )
            elif not _is_discrete_quarter(income) or not _is_discrete_quarter(prior_q):
                record(
                    _make_result(
                        metric_key="revenue_growth_qoq",
                        target=income,
                        unit_scale=UnitScale.PERCENT,
                        value=None,
                        reason=UnavailableReason.PERIOD_MISMATCH,
                        reason_detail=(
                            "Cumulative (YTD) quarterly statement cannot be compared QoQ as a "
                            "discrete quarter."
                        ),
                        input_references={"statement_ids": [str(income.id), str(prior_q.id)]},
                    )
                )
            else:
                curr_err, curr_detail = _check_currency(income, prior_q)
                if curr_err is not None:
                    record(
                        _make_result(
                            metric_key="revenue_growth_qoq",
                            target=income,
                            unit_scale=UnitScale.PERCENT,
                            value=None,
                            reason=curr_err,
                            reason_detail=curr_detail,
                            input_references={"statement_ids": [str(income.id), str(prior_q.id)]},
                        )
                    )
                else:
                    self._record_growth(
                        "revenue_growth_qoq",
                        income,
                        prior_q,
                        curr_rev,
                        "revenue",
                        base_scale,
                        record,
                    )

        # ROE and ROCE (strictly require opening and closing balance sheets)
        closing_bs = balance_by_period.get((income.fiscal_year, income.fiscal_quarter))
        opening_bs = _find_opening_balance_sheet(income, balance_by_period)
        self._calculate_return_metrics(
            income, closing_bs, opening_bs, curr_pat, curr_ebit, base_scale, record
        )

    def _record_growth(
        self,
        metric_key: str,
        current_stmt: StatementSnapshot,
        prior_stmt: StatementSnapshot,
        current_val: Decimal | None,
        canonical_key: str,
        target_scale: UnitScale,
        record,  # type: ignore[no-untyped-def]
    ) -> None:
        try:
            prior_val, prior_alias = _normalized_item(prior_stmt, canonical_key, target_scale)
        except UnitScaleError as exc:
            record(
                _make_result(
                    metric_key=metric_key,
                    target=current_stmt,
                    unit_scale=UnitScale.PERCENT,
                    value=None,
                    reason=UnavailableReason.UNIT_SCALE_MISMATCH,
                    reason_detail=str(exc),
                    input_references={"statement_ids": [str(current_stmt.id), str(prior_stmt.id)]},
                )
            )
            return

        val, reason, detail = compute_growth_pct(current_val, prior_val)
        record(
            _make_result(
                metric_key=metric_key,
                target=current_stmt,
                unit_scale=UnitScale.PERCENT,
                value=val,
                reason=reason,
                reason_detail=detail,
                input_references={
                    "statement_ids": [str(current_stmt.id), str(prior_stmt.id)],
                    "prior_alias": prior_alias,
                    "normalized_scale": target_scale.value,
                },
            )
        )

    def _calculate_return_metrics(
        self,
        income: StatementSnapshot,
        closing_bs: StatementSnapshot | None,
        opening_bs: StatementSnapshot | None,
        curr_pat: Decimal | None,
        curr_ebit: Decimal | None,
        base_scale: UnitScale,
        record,  # type: ignore[no-untyped-def]
    ) -> None:
        if closing_bs is None or opening_bs is None:
            for mk, label in (("roe", "equity"), ("roce", "capital employed")):
                record(
                    _make_result(
                        metric_key=mk,
                        target=income,
                        unit_scale=UnitScale.PERCENT,
                        value=None,
                        reason=UnavailableReason.MISSING_OPENING_BALANCE,
                        reason_detail=(
                            f"Both opening and closing balance sheets are required for average "
                            f"{label}; closing balance is not substituted."
                        ),
                        input_references={"statement_ids": [str(income.id)]},
                    )
                )
            return

        for bs in (opening_bs, closing_bs):
            curr_err, curr_detail = _check_currency(income, bs)
            if curr_err is not None:
                for mk in ("roe", "roce"):
                    record(
                        _make_result(
                            metric_key=mk,
                            target=income,
                            unit_scale=UnitScale.PERCENT,
                            value=None,
                            reason=curr_err,
                            reason_detail=curr_detail,
                            input_references={
                                "statement_ids": [
                                    str(income.id),
                                    str(opening_bs.id),
                                    str(closing_bs.id),
                                ],
                            },
                        )
                    )
                return

        try:
            open_eq, _ = _normalized_item(opening_bs, "total_equity", base_scale)
            close_eq, _ = _normalized_item(closing_bs, "total_equity", base_scale)
            open_ce, _ = _capital_employed(opening_bs, base_scale)
            close_ce, _ = _capital_employed(closing_bs, base_scale)
        except UnitScaleError as exc:
            for mk in ("roe", "roce"):
                record(
                    _make_result(
                        metric_key=mk,
                        target=income,
                        unit_scale=UnitScale.PERCENT,
                        value=None,
                        reason=UnavailableReason.UNIT_SCALE_MISMATCH,
                        reason_detail=str(exc),
                        input_references={
                            "statement_ids": [
                                str(income.id),
                                str(opening_bs.id),
                                str(closing_bs.id),
                            ],
                        },
                    )
                )
            return

        refs = {
            "statement_ids": [str(income.id), str(opening_bs.id), str(closing_bs.id)],
            "source_ids": [
                str(income.source_id),
                str(opening_bs.source_id),
                str(closing_bs.source_id),
            ],
            "income_statement_id": str(income.id),
            "opening_balance_sheet_id": str(opening_bs.id),
            "closing_balance_sheet_id": str(closing_bs.id),
            "normalized_scale": base_scale.value,
            "balance_method": "average_opening_closing",
        }

        val, reason, detail = compute_return_on_average_balance_pct(
            curr_pat, open_eq, close_eq, label="equity"
        )
        record(
            _make_result(
                metric_key="roe",
                target=income,
                unit_scale=UnitScale.PERCENT,
                value=val,
                reason=reason,
                reason_detail=detail,
                input_references=refs,
            )
        )

        val, reason, detail = compute_return_on_average_balance_pct(
            curr_ebit, open_ce, close_ce, label="capital employed"
        )
        record(
            _make_result(
                metric_key="roce",
                target=income,
                unit_scale=UnitScale.PERCENT,
                value=val,
                reason=reason,
                reason_detail=detail,
                input_references=refs,
            )
        )

    def _calculate_leverage_metrics(
        self,
        balance: StatementSnapshot,
        record,  # type: ignore[no-untyped-def]
    ) -> None:
        debt, debt_alias = _normalized_item(balance, "total_debt", balance.unit_scale)
        equity, eq_alias = _normalized_item(balance, "total_equity", balance.unit_scale)
        val, reason, detail = compute_debt_to_equity(debt, equity)
        record(
            _make_result(
                metric_key="debt_to_equity",
                target=balance,
                unit_scale=UnitScale.RATIO,
                value=val,
                reason=reason,
                reason_detail=detail,
                input_references={
                    "statement_ids": [str(balance.id)],
                    "total_debt_alias": debt_alias,
                    "total_equity_alias": eq_alias,
                },
            )
        )

    def _calculate_cash_flow_metrics(
        self,
        cash: StatementSnapshot,
        income: StatementSnapshot | None,
        record,  # type: ignore[no-untyped-def]
    ) -> None:
        ocf, ocf_alias = _normalized_item(cash, "operating_cash_flow", cash.unit_scale)
        capex, capex_alias = _normalized_item(cash, "capital_expenditure", cash.unit_scale)

        if ocf is None:
            record(
                _make_result(
                    metric_key="operating_cash_flow",
                    target=cash,
                    unit_scale=cash.unit_scale,
                    currency=cash.currency,
                    value=None,
                    reason=UnavailableReason.MISSING_INPUT,
                    reason_detail="Operating cash flow line item is missing.",
                    input_references={"statement_ids": [str(cash.id)]},
                )
            )
        else:
            record(
                _make_result(
                    metric_key="operating_cash_flow",
                    target=cash,
                    unit_scale=cash.unit_scale,
                    currency=cash.currency,
                    value=round_metric(ocf),
                    reason=None,
                    reason_detail=None,
                    input_references={
                        "statement_ids": [str(cash.id)],
                        "operating_cash_flow_alias": ocf_alias,
                    },
                )
            )

        fcf_val, fcf_reason, fcf_detail = compute_free_cash_flow(ocf, capex)
        record(
            _make_result(
                metric_key="free_cash_flow",
                target=cash,
                unit_scale=cash.unit_scale,
                currency=cash.currency,
                value=fcf_val,
                reason=fcf_reason,
                reason_detail=fcf_detail,
                input_references={
                    "statement_ids": [str(cash.id)],
                    "operating_cash_flow_alias": ocf_alias,
                    "capital_expenditure_alias": capex_alias,
                },
            )
        )

        # Operating cash flow / net profit
        if income is None:
            record(
                _make_result(
                    metric_key="ocf_to_net_profit",
                    target=cash,
                    unit_scale=UnitScale.RATIO,
                    value=None,
                    reason=UnavailableReason.MISSING_INPUT,
                    reason_detail="Matching income statement is required for OCF / net profit.",
                    input_references={"statement_ids": [str(cash.id)]},
                )
            )
            return

        curr_err, curr_detail = _check_currency(cash, income)
        if curr_err is not None:
            record(
                _make_result(
                    metric_key="ocf_to_net_profit",
                    target=cash,
                    unit_scale=UnitScale.RATIO,
                    value=None,
                    reason=curr_err,
                    reason_detail=curr_detail,
                    input_references={"statement_ids": [str(cash.id), str(income.id)]},
                )
            )
            return

        try:
            net_profit, pat_alias = _normalized_item(income, "net_profit", cash.unit_scale)
        except UnitScaleError as exc:
            record(
                _make_result(
                    metric_key="ocf_to_net_profit",
                    target=cash,
                    unit_scale=UnitScale.RATIO,
                    value=None,
                    reason=UnavailableReason.UNIT_SCALE_MISMATCH,
                    reason_detail=str(exc),
                    input_references={"statement_ids": [str(cash.id), str(income.id)]},
                )
            )
            return

        ratio_val, ratio_reason, ratio_detail, ratio_warnings = compute_ocf_to_net_profit(
            ocf, net_profit
        )
        record(
            _make_result(
                metric_key="ocf_to_net_profit",
                target=cash,
                unit_scale=UnitScale.RATIO,
                value=ratio_val,
                reason=ratio_reason,
                reason_detail=ratio_detail,
                warnings=ratio_warnings,
                input_references={
                    "statement_ids": [str(cash.id), str(income.id)],
                    "operating_cash_flow_alias": ocf_alias,
                    "net_profit_alias": pat_alias,
                },
            )
        )
