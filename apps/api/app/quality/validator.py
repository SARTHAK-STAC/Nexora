"""Deterministic data-quality validation orchestrator."""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from app.financial.schemas import StatementSnapshot
from app.models.enums import ReportingBasis, StatementType
from app.quality.rules import (
    validate_balance_sheet,
    validate_cash_flow,
    validate_cross_statement,
    validate_general_statement,
    validate_income_statement,
)
from app.quality.schemas import (
    RULE_VERSION,
    SourceMetadata,
    ValidationCheckResult,
    ValidationReport,
    ValidationStatus,
    ValidationSummary,
    ValidationTolerances,
)


class FinancialDataQualityValidator:
    """Runs deterministic quality checks over a company's latest statements."""

    def validate(
        self,
        *,
        company_id: uuid.UUID,
        reporting_basis: ReportingBasis,
        statements: Sequence[StatementSnapshot],
        sources_by_id: dict[uuid.UUID, SourceMetadata] | None = None,
        tolerances: ValidationTolerances | None = None,
    ) -> ValidationReport:
        """Execute single-statement, provenance, and cross-statement validation rules."""
        active_tolerances = tolerances or ValidationTolerances()
        eligible = [
            s
            for s in statements
            if s.company_id == company_id and s.reporting_basis == reporting_basis and s.is_latest
        ]

        checks: list[ValidationCheckResult] = []
        for stmt in eligible:
            source_meta = sources_by_id.get(stmt.source_id) if sources_by_id else None
            checks.extend(validate_general_statement(stmt, source_meta))

            if stmt.statement_type == StatementType.BALANCE_SHEET:
                checks.extend(validate_balance_sheet(stmt, active_tolerances))
            elif stmt.statement_type == StatementType.INCOME_STATEMENT:
                checks.extend(validate_income_statement(stmt, active_tolerances))
            elif stmt.statement_type == StatementType.CASH_FLOW:
                checks.extend(validate_cash_flow(stmt, active_tolerances))

        checks.extend(validate_cross_statement(eligible, active_tolerances))

        passed = sum(1 for c in checks if c.status == ValidationStatus.PASS)
        warnings = sum(1 for c in checks if c.status == ValidationStatus.WARNING)
        failed = sum(1 for c in checks if c.status == ValidationStatus.FAIL)

        if failed > 0:
            overall = ValidationStatus.FAIL
        elif warnings > 0:
            overall = ValidationStatus.WARNING
        else:
            overall = ValidationStatus.PASS

        return ValidationReport(
            company_id=company_id,
            reporting_basis=reporting_basis,
            overall_status=overall,
            rule_version=RULE_VERSION,
            validated_at=datetime.now(UTC),
            tolerances=active_tolerances,
            summary=ValidationSummary(
                total_checks=len(checks),
                passed=passed,
                warnings=warnings,
                failed=failed,
            ),
            checks=checks,
        )
