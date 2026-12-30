"""Canonical line-item aliases and exact Decimal unit-scale normalization."""

from decimal import Decimal, InvalidOperation
from typing import Any

from app.financial.exceptions import UnitScaleError
from app.models.enums import UnitScale

# Explicit ordered alias maps — never silently substitute unrelated accounting concepts.
LINE_ITEM_ALIASES: dict[str, tuple[str, ...]] = {
    "revenue": (
        "revenue",
        "revenue_from_operations",
        "net_sales",
        "sales",
        "operating_revenue",
    ),
    "gross_profit": ("gross_profit",),
    "cost_of_goods_sold": (
        "cost_of_goods_sold",
        "cogs",
        "cost_of_materials_consumed",
    ),
    "operating_profit": (
        "operating_profit",
        "ebit",
    ),
    "net_profit": (
        "net_profit",
        "pat",
        "profit_after_tax",
        "profit_for_the_period",
    ),
    "eps": (
        "eps_diluted",
        "diluted_eps",
        "eps_basic",
        "basic_eps",
        "eps",
    ),
    "total_equity": (
        "total_equity",
        "shareholders_equity",
        "total_shareholders_equity",
        "net_worth",
    ),
    "total_debt": (
        "total_debt",
        "total_borrowings",
        "borrowings",
    ),
    "total_assets": ("total_assets",),
    "current_liabilities": (
        "current_liabilities",
        "total_current_liabilities",
    ),
    "operating_cash_flow": (
        "operating_cash_flow",
        "cash_flow_from_operations",
        "net_cash_from_operating_activities",
        "cfo",
    ),
    "capital_expenditure": (
        "capital_expenditure",
        "capex",
        "purchase_of_ppe",
        "additions_to_ppe",
    ),
}

# Exact base-currency multipliers within each currency family.
_MONETARY_SCALE_MULTIPLIERS: dict[str, dict[UnitScale, Decimal]] = {
    "INR": {
        UnitScale.INR_ACTUAL: Decimal("1"),
        UnitScale.INR_THOUSAND: Decimal("1000"),
        UnitScale.INR_LAKH: Decimal("100000"),
        UnitScale.INR_CRORE: Decimal("10000000"),
    },
    "USD": {
        UnitScale.USD_ACTUAL: Decimal("1"),
        UnitScale.USD_MILLION: Decimal("1000000"),
    },
}


def resolve_line_item(
    line_items: dict[str, Any],
    canonical_key: str,
) -> tuple[Decimal | None, str | None]:
    """Resolve a canonical financial line item to an exact Decimal without coercion.

    Returns `(None, None)` when absent or explicitly `None`. Never substitutes `0`.
    """
    aliases = LINE_ITEM_ALIASES.get(canonical_key, (canonical_key,))
    normalized_lookup = {k.strip().lower(): (k, v) for k, v in line_items.items()}

    for alias in aliases:
        match = normalized_lookup.get(alias)
        if match is None:
            continue
        raw_key, raw_value = match
        if raw_value is None:
            return None, raw_key
        if isinstance(raw_value, bool):
            return None, raw_key
        if isinstance(raw_value, Decimal):
            return (raw_value if raw_value.is_finite() else None), raw_key
        if isinstance(raw_value, float):
            # Reject binary floating-point inputs to prevent precision drift.
            raise TypeError(
                f"Binary float is not allowed for financial line item '{raw_key}'. "
                "Provide Decimal or string."
            )
        try:
            parsed = Decimal(str(raw_value).strip())
        except (InvalidOperation, ValueError):
            return None, raw_key
        return (parsed if parsed.is_finite() else None), raw_key

    return None, None


def normalize_unit_scale(
    value: Decimal,
    from_scale: UnitScale,
    to_scale: UnitScale,
    currency: str,
) -> Decimal:
    """Convert a monetary Decimal exactly between compatible unit scales."""
    if from_scale == to_scale:
        return value

    family = _MONETARY_SCALE_MULTIPLIERS.get(currency.upper())
    if family is None or from_scale not in family or to_scale not in family:
        raise UnitScaleError(
            f"Cannot normalize '{from_scale.value}' to '{to_scale.value}' for currency "
            f"'{currency}'."
        )

    return value * (family[from_scale] / family[to_scale])
