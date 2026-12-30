"""Read-only endpoint for deterministic financial data quality validation."""

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.financial.persistence import _to_snapshot
from app.models.company import Company
from app.models.enums import ReportingBasis
from app.models.financial_statement import FinancialStatement
from app.quality.schemas import SourceMetadata, ValidationReport, ValidationTolerances
from app.quality.validator import FinancialDataQualityValidator

router = APIRouter(prefix="/companies/{company_id}", tags=["data-quality"])


_DEFAULT_ABS_TOLERANCE = Decimal("1.00")
_DEFAULT_REL_TOLERANCE_PCT = Decimal("0.50")
_ZERO = Decimal("0")


@router.get(
    "/quality",
    response_model=ValidationReport,
    summary="Run read-only financial data quality checks for a company",
)
def get_company_data_quality(
    company_id: uuid.UUID,
    reporting_basis: ReportingBasis,
    fiscal_year: int | None = Query(default=None, ge=1900, le=2200),
    fiscal_quarter: int | None = Query(default=None, ge=1, le=4),
    absolute_tolerance: Decimal = Query(default=_DEFAULT_ABS_TOLERANCE, ge=_ZERO),  # noqa: B008
    relative_tolerance_pct: Decimal = Query(default=_DEFAULT_REL_TOLERANCE_PCT, ge=_ZERO),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> ValidationReport:
    """Execute deterministic validation rules on the latest stored statements."""
    if db.get(Company, company_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found.")

    filters = [
        FinancialStatement.company_id == company_id,
        FinancialStatement.reporting_basis == reporting_basis,
        FinancialStatement.is_latest.is_(True),
    ]
    if fiscal_year is not None:
        filters.append(FinancialStatement.fiscal_year == fiscal_year)
    if fiscal_quarter is not None:
        filters.append(FinancialStatement.fiscal_quarter == fiscal_quarter)

    rows = db.scalars(
        select(FinancialStatement).options(selectinload(FinancialStatement.source)).where(*filters)
    ).all()

    snapshots = [_to_snapshot(row) for row in rows]
    sources_by_id = {
        row.source_id: SourceMetadata(
            source_id=row.source.id,
            provider_name=row.source.provider_name,
            source_url=row.source.source_url,
            document_reference=row.source.document_reference,
            verification_status=row.source.verification_status,
            licensing_status=row.source.licensing_status,
        )
        for row in rows
        if row.source is not None
    }

    tolerances = ValidationTolerances(
        absolute_tolerance=absolute_tolerance,
        relative_tolerance_pct=relative_tolerance_pct,
    )
    return FinancialDataQualityValidator().validate(
        company_id=company_id,
        reporting_basis=reporting_basis,
        statements=snapshots,
        sources_by_id=sources_by_id,
        tolerances=tolerances,
    )
