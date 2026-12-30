"""Explicit, traceable validation rules for financial ingestion inputs."""

from datetime import date
from decimal import Decimal

from app.ingestion.exceptions import DataValidationError
from app.ingestion.schemas import (
    NormalizedCompanyInput,
    NormalizedMetricInput,
    NormalizedStatementInput,
    ProvenanceInput,
)
from app.models.enums import ReportingBasis, UnitScale

SUPPORTED_CURRENCIES: frozenset[str] = frozenset({"INR", "USD"})
VALID_UNIT_SCALES: frozenset[UnitScale] = frozenset(UnitScale)
VALID_REPORTING_BASES: frozenset[ReportingBasis] = frozenset(ReportingBasis)
MIN_FISCAL_YEAR = 1900
MAX_FISCAL_YEAR = 2200


def validate_provenance(provenance: ProvenanceInput) -> None:
    """Validate mandatory source provenance fields."""
    if not provenance.provider_name.strip():
        raise DataValidationError("Provenance provider_name cannot be empty.")
    if provenance.retrieved_at.tzinfo is None:
        raise DataValidationError("Provenance retrieved_at must be timezone-aware.")
    if provenance.published_at is not None and provenance.published_at.tzinfo is None:
        raise DataValidationError("Provenance published_at must be timezone-aware when provided.")
    if provenance.data_revision < 1:
        raise DataValidationError("Provenance data_revision must be >= 1.")


def validate_company(company: NormalizedCompanyInput) -> None:
    """Validate company name and require at least one canonical identifier."""
    if not company.name.strip():
        raise DataValidationError("Company name cannot be empty.")
    has_identifier = any(
        val is not None and val.strip() != ""
        for val in (company.nse_symbol, company.bse_security_code, company.isin)
    )
    if not has_identifier:
        raise DataValidationError(
            "Company must provide at least one identifier: nse_symbol, bse_security_code, or isin."
        )


def validate_fiscal_period(
    fiscal_year: int,
    fiscal_quarter: int | None,
    period_start: date,
    period_end: date,
    reporting_date: date | None = None,
) -> None:
    """Validate fiscal year, optional quarter, and chronological date ordering."""
    if not (MIN_FISCAL_YEAR <= fiscal_year <= MAX_FISCAL_YEAR):
        raise DataValidationError(
            f"fiscal_year {fiscal_year} is outside supported range "
            f"[{MIN_FISCAL_YEAR}, {MAX_FISCAL_YEAR}]."
        )
    if fiscal_quarter is not None and not (1 <= fiscal_quarter <= 4):
        raise DataValidationError(f"fiscal_quarter must be between 1 and 4, got {fiscal_quarter}.")
    if period_end < period_start:
        raise DataValidationError(
            f"period_end ({period_end.isoformat()}) cannot precede "
            f"period_start ({period_start.isoformat()})."
        )
    if reporting_date is not None and reporting_date < period_start:
        raise DataValidationError(
            f"reporting_date ({reporting_date.isoformat()}) cannot precede "
            f"period_start ({period_start.isoformat()})."
        )


def validate_currency(currency: str | None, *, required: bool) -> None:
    """Validate ISO currency codes against the supported allowlist."""
    if currency is None:
        if required:
            raise DataValidationError("currency is required for financial statements.")
        return
    if currency.upper() not in SUPPORTED_CURRENCIES:
        raise DataValidationError(
            f"Unsupported currency '{currency}'. Supported currencies: "
            f"{', '.join(sorted(SUPPORTED_CURRENCIES))}."
        )


def validate_decimal_value(value: Decimal | None, *, field_name: str) -> None:
    """Reject NaN/Infinity while strictly keeping None distinct from Decimal('0')."""
    if value is None:
        return
    if not value.is_finite():
        raise DataValidationError(f"{field_name} must be a finite decimal value, got {value!r}.")


def validate_statement_input(payload: NormalizedStatementInput) -> None:
    """Run all validation rules against a normalized financial statement."""
    validate_provenance(payload.provenance)
    validate_fiscal_period(
        payload.fiscal_year,
        payload.fiscal_quarter,
        payload.period_start,
        payload.period_end,
        payload.reporting_date,
    )
    if payload.reporting_basis not in VALID_REPORTING_BASES:
        raise DataValidationError(f"Invalid reporting_basis: {payload.reporting_basis!r}.")
    if payload.unit_scale not in VALID_UNIT_SCALES:
        raise DataValidationError(f"Invalid unit_scale: {payload.unit_scale!r}.")
    validate_currency(payload.currency, required=True)
    if not payload.line_items:
        raise DataValidationError("Financial statement line_items cannot be empty.")
    for key, val in payload.line_items.items():
        if not key.strip():
            raise DataValidationError("Financial statement line_item keys cannot be empty.")
        validate_decimal_value(val, field_name=f"line_items[{key!r}]")


def validate_metric_input(payload: NormalizedMetricInput) -> None:
    """Run all validation rules against a normalized financial metric."""
    validate_provenance(payload.provenance)
    validate_fiscal_period(
        payload.fiscal_year,
        payload.fiscal_quarter,
        payload.period_start,
        payload.period_end,
    )
    if payload.reporting_basis not in VALID_REPORTING_BASES:
        raise DataValidationError(f"Invalid reporting_basis: {payload.reporting_basis!r}.")
    if payload.unit_scale not in VALID_UNIT_SCALES:
        raise DataValidationError(f"Invalid unit_scale: {payload.unit_scale!r}.")
    validate_currency(payload.currency, required=False)
    validate_decimal_value(payload.metric_value, field_name="metric_value")
    if not payload.metric_key.strip():
        raise DataValidationError("metric_key cannot be empty.")
