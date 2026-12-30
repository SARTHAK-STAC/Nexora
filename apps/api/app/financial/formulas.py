"""Pure Decimal financial formulas — zero floating-point arithmetic.

Rounding policy:
- Full Decimal precision is preserved throughout intermediate steps.
- Final stored/returned values are quantized to 6 decimal places using ROUND_HALF_UP
  to align with PostgreSQL NUMERIC(24, 6).
- Percentages are expressed in percentage points (e.g., 25.000000 represents 25%).
- Ratios are expressed as raw multiples (e.g., 0.500000 represents 0.5x).
"""

from decimal import ROUND_HALF_UP, Decimal

from app.financial.schemas import QUANTIZE_SCALE, UnavailableReason

HUNDRED = Decimal("100")
TWO = Decimal("2")
ZERO = Decimal("0")


def round_metric(value: Decimal) -> Decimal:
    """Quantize final Decimal metric value using ROUND_HALF_UP to 6 decimal places."""
    return value.quantize(QUANTIZE_SCALE, rounding=ROUND_HALF_UP)


def compute_growth_pct(
    current: Decimal | None,
    previous: Decimal | None,
    *,
    reject_sign_change: bool = True,
) -> tuple[Decimal | None, UnavailableReason | None, str | None]:
    """Compute period-over-period growth percentage: ((current - previous) / previous) * 100.

    Returns unavailable for missing inputs, zero denominators, or sign reversals
    (e.g., loss to profit, profit to loss, or negative base).
    """
    if current is None or previous is None:
        return None, UnavailableReason.MISSING_INPUT, "Current or prior period value is missing."
    if previous == ZERO:
        return None, UnavailableReason.ZERO_DENOMINATOR, "Prior period value is zero."
    if reject_sign_change and (previous < ZERO or current < ZERO):
        return (
            None,
            UnavailableReason.SIGN_CHANGE,
            "Growth percentage suppressed due to negative value or sign change.",
        )
    result = ((current - previous) / previous) * HUNDRED
    return round_metric(result), None, None


def compute_margin_pct(
    numerator: Decimal | None,
    revenue: Decimal | None,
) -> tuple[Decimal | None, UnavailableReason | None, str | None]:
    """Compute profitability margin percentage: (numerator / revenue) * 100."""
    if numerator is None or revenue is None:
        return None, UnavailableReason.MISSING_INPUT, "Numerator or revenue is missing."
    if revenue == ZERO:
        return None, UnavailableReason.ZERO_DENOMINATOR, "Revenue is zero."
    if revenue < ZERO:
        return None, UnavailableReason.NEGATIVE_DENOMINATOR, "Revenue is negative."
    return round_metric((numerator / revenue) * HUNDRED), None, None


def compute_return_on_average_balance_pct(
    numerator: Decimal | None,
    opening_balance: Decimal | None,
    closing_balance: Decimal | None,
    *,
    label: str,
) -> tuple[Decimal | None, UnavailableReason | None, str | None]:
    """Compute return ratio (%) using the average of opening and closing balance-sheet figures.

    Never silently substitutes closing balance when opening balance is unavailable.
    """
    if opening_balance is None or closing_balance is None:
        return (
            None,
            UnavailableReason.MISSING_OPENING_BALANCE,
            f"Opening and closing {label} are required; closing balance is not substituted.",
        )
    if numerator is None:
        return None, UnavailableReason.MISSING_INPUT, f"Numerator for {label} return is missing."

    average_balance = (opening_balance + closing_balance) / TWO
    if average_balance == ZERO:
        return None, UnavailableReason.ZERO_DENOMINATOR, f"Average {label} is zero."
    if average_balance < ZERO:
        return None, UnavailableReason.NEGATIVE_DENOMINATOR, f"Average {label} is negative."
    return round_metric((numerator / average_balance) * HUNDRED), None, None


def compute_debt_to_equity(
    total_debt: Decimal | None,
    total_equity: Decimal | None,
) -> tuple[Decimal | None, UnavailableReason | None, str | None]:
    """Compute Debt-to-Equity ratio: total_debt / total_equity."""
    if total_debt is None or total_equity is None:
        return None, UnavailableReason.MISSING_INPUT, "Total debt or total equity is missing."
    if total_equity == ZERO:
        return None, UnavailableReason.ZERO_DENOMINATOR, "Total equity is zero."
    if total_equity < ZERO:
        return None, UnavailableReason.NEGATIVE_DENOMINATOR, "Total equity is negative."
    return round_metric(total_debt / total_equity), None, None


def compute_free_cash_flow(
    operating_cash_flow: Decimal | None,
    capital_expenditure: Decimal | None,
) -> tuple[Decimal | None, UnavailableReason | None, str | None]:
    """Compute Free Cash Flow: operating_cash_flow - abs(capital_expenditure).

    Using abs(capex) handles cash-flow conventions where capex outflow is reported
    either as a positive figure or as a negative cash outflow.
    """
    if operating_cash_flow is None or capital_expenditure is None:
        return (
            None,
            UnavailableReason.MISSING_INPUT,
            "Operating cash flow and capital expenditure are both required for FCF.",
        )
    return round_metric(operating_cash_flow - abs(capital_expenditure)), None, None


def compute_ocf_to_net_profit(
    operating_cash_flow: Decimal | None,
    net_profit: Decimal | None,
) -> tuple[Decimal | None, UnavailableReason | None, str | None, list[str]]:
    """Compute cash-conversion ratio: operating_cash_flow / net_profit.

    When net_profit is negative, the ratio is mathematically defined and returned
    with an explicit interpretation warning rather than silently discarded.
    """
    if operating_cash_flow is None or net_profit is None:
        return (
            None,
            UnavailableReason.MISSING_INPUT,
            "Operating cash flow or net profit is missing.",
            [],
        )
    if net_profit == ZERO:
        return None, UnavailableReason.ZERO_DENOMINATOR, "Net profit is zero.", []
    warnings: list[str] = []
    if net_profit < ZERO:
        warnings.append(
            "Negative net profit denominator; interpret OCF / net profit cautiously "
            "(cash-conversion sign is inverted)."
        )
    return round_metric(operating_cash_flow / net_profit), None, None, warnings
