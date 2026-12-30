"""Typed schemas for deterministic financial data quality validation results."""

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import LicensingStatus, ReportingBasis, VerificationStatus

RULE_VERSION = "data_quality_v1"


class ValidationStatus(StrEnum):
    """Overall or per-check validation outcome."""

    PASS = "pass"
    WARNING = "warning"
    FAIL = "fail"


class CheckSeverity(StrEnum):
    """Severity classification for individual validation checks."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class ValidationTolerances(BaseModel):
    """Configurable tolerances for accounting reconciliation checks.

    A check passes when |actual - expected| <= max(absolute_tolerance,
    |expected| * relative_tolerance_pct / 100).
    """

    model_config = ConfigDict(frozen=True)

    absolute_tolerance: Decimal = Field(default=Decimal("1.00"), ge=Decimal("0"))
    relative_tolerance_pct: Decimal = Field(default=Decimal("0.50"), ge=Decimal("0"))

    def effective_tolerance(self, expected: Decimal) -> Decimal:
        """Compute the exact Decimal tolerance threshold for an expected value."""
        relative_tol = (abs(expected) * self.relative_tolerance_pct) / Decimal("100")
        return max(self.absolute_tolerance, relative_tol)


class SourceMetadata(BaseModel):
    """Lightweight provenance metadata passed to general data-quality checks."""

    model_config = ConfigDict(frozen=True)

    source_id: uuid.UUID
    provider_name: str
    source_url: str | None = None
    document_reference: str | None = None
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    licensing_status: LicensingStatus = LicensingStatus.PENDING_REVIEW


class ValidationCheckResult(BaseModel):
    """Structured result for a single deterministic validation rule."""

    check_id: str
    status: ValidationStatus
    severity: CheckSeverity
    message: str
    statement_ids: list[uuid.UUID] = []
    line_items: list[str] = []
    actual_value: Decimal | None = None
    expected_value: Decimal | None = None
    tolerance_used: Decimal | None = None
    fiscal_year: int | None = None
    fiscal_quarter: int | None = None
    reporting_basis: ReportingBasis | None = None


class ValidationSummary(BaseModel):
    """Roll-up counts for a validation report."""

    total_checks: int
    passed: int
    warnings: int
    failed: int


class ValidationReport(BaseModel):
    """Complete timestamped and versioned validation report for a company/basis."""

    company_id: uuid.UUID
    reporting_basis: ReportingBasis
    overall_status: ValidationStatus
    rule_version: str = RULE_VERSION
    validated_at: datetime
    tolerances: ValidationTolerances
    summary: ValidationSummary
    checks: list[ValidationCheckResult]
