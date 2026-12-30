"""Typed schemas for deterministic financial calculation inputs and outputs."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.enums import ReportingBasis, StatementType, UnitScale

FORMULA_VERSION = "financial_engine_v1"
QUANTIZE_SCALE = Decimal("0.000001")


class CalculationStatus(StrEnum):
    """Outcome status for an attempted metric calculation."""

    CALCULATED = "calculated"
    UNAVAILABLE = "unavailable"


class UnavailableReason(StrEnum):
    """Explicit reason why a metric could not be calculated reliably."""

    MISSING_INPUT = "missing_input"
    ZERO_DENOMINATOR = "zero_denominator"
    NEGATIVE_DENOMINATOR = "negative_denominator"
    SIGN_CHANGE = "sign_change"
    MISSING_PRIOR_PERIOD = "missing_prior_period"
    MISSING_OPENING_BALANCE = "missing_opening_balance"
    CURRENCY_MISMATCH = "currency_mismatch"
    UNIT_SCALE_MISMATCH = "unit_scale_mismatch"
    BASIS_MISMATCH = "basis_mismatch"
    PERIOD_MISMATCH = "period_mismatch"


class StatementSnapshot(BaseModel):
    """Database-independent snapshot of a single verified financial statement revision."""

    model_config = ConfigDict(frozen=True)

    id: uuid.UUID
    company_id: uuid.UUID
    source_id: uuid.UUID
    statement_type: StatementType
    reporting_basis: ReportingBasis
    fiscal_year: int
    fiscal_quarter: int | None
    period_start: date
    period_end: date
    currency: str
    unit_scale: UnitScale
    revision_number: int
    is_latest: bool
    line_items: dict[str, Any]


class CalculatedMetricResult(BaseModel):
    """Structured result for a single calculated or unavailable financial metric."""

    metric_key: str
    status: CalculationStatus
    value: Decimal | None = None
    currency: str | None = None
    unit_scale: UnitScale
    reporting_basis: ReportingBasis
    fiscal_year: int
    fiscal_quarter: int | None = None
    period_start: date
    period_end: date
    formula_version: str = FORMULA_VERSION
    reason: UnavailableReason | None = None
    reason_detail: str | None = None
    source_statement_id: uuid.UUID | None = None
    source_id: uuid.UUID | None = None
    warnings: list[str] = []
    input_references: dict[str, Any] = {}


class CalculationBatchResult(BaseModel):
    """Output returned by FinancialCalculator for a company and reporting basis."""

    company_id: uuid.UUID
    reporting_basis: ReportingBasis
    formula_version: str = FORMULA_VERSION
    calculated_at: datetime
    calculated: list[CalculatedMetricResult]
    unavailable: list[CalculatedMetricResult]
