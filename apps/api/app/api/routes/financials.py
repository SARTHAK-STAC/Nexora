"""Versioned retrieval endpoints for stored financial statements and metrics."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models.company import Company
from app.models.enums import ReportingBasis, StatementType
from app.models.financial_metric import FinancialMetric
from app.models.financial_statement import FinancialStatement
from app.schemas.financial import (
    FinancialMetricResponse,
    FinancialStatementResponse,
    PaginatedResponse,
)

router = APIRouter(prefix="/companies/{company_id}", tags=["financials"])


def _ensure_company_exists(db: Session, company_id: uuid.UUID) -> None:
    if db.get(Company, company_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found.")


@router.get(
    "/statements",
    response_model=PaginatedResponse[FinancialStatementResponse],
    summary="Retrieve stored financial statements for a company",
)
def list_company_statements(
    company_id: uuid.UUID,
    statement_type: StatementType | None = None,
    reporting_basis: ReportingBasis | None = None,
    fiscal_year: int | None = Query(default=None, ge=1900, le=2200),
    latest_only: bool = True,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),  # noqa: B008
) -> PaginatedResponse[FinancialStatementResponse]:
    """Return paginated financial statements with explicit basis and source provenance."""
    _ensure_company_exists(db, company_id)

    filters = [FinancialStatement.company_id == company_id]
    if statement_type is not None:
        filters.append(FinancialStatement.statement_type == statement_type)
    if reporting_basis is not None:
        filters.append(FinancialStatement.reporting_basis == reporting_basis)
    if fiscal_year is not None:
        filters.append(FinancialStatement.fiscal_year == fiscal_year)
    if latest_only:
        filters.append(FinancialStatement.is_latest.is_(True))

    total = db.scalar(select(func.count(FinancialStatement.id)).where(*filters)) or 0
    rows = db.scalars(
        select(FinancialStatement)
        .options(selectinload(FinancialStatement.source))
        .where(*filters)
        .order_by(FinancialStatement.period_end.desc(), FinancialStatement.revision_number.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    return PaginatedResponse(
        items=[FinancialStatementResponse.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/metrics",
    response_model=PaginatedResponse[FinancialMetricResponse],
    summary="Retrieve stored financial metrics for a company",
)
def list_company_metrics(
    company_id: uuid.UUID,
    metric_key: str | None = None,
    reporting_basis: ReportingBasis | None = None,
    fiscal_year: int | None = Query(default=None, ge=1900, le=2200),
    latest_only: bool = True,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),  # noqa: B008
) -> PaginatedResponse[FinancialMetricResponse]:
    """Return paginated financial metrics with exact decimal values and provenance."""
    _ensure_company_exists(db, company_id)

    filters = [FinancialMetric.company_id == company_id]
    if metric_key is not None and metric_key.strip():
        filters.append(FinancialMetric.metric_key == metric_key.strip())
    if reporting_basis is not None:
        filters.append(FinancialMetric.reporting_basis == reporting_basis)
    if fiscal_year is not None:
        filters.append(FinancialMetric.fiscal_year == fiscal_year)
    if latest_only:
        filters.append(FinancialMetric.is_latest.is_(True))

    total = db.scalar(select(func.count(FinancialMetric.id)).where(*filters)) or 0
    rows = db.scalars(
        select(FinancialMetric)
        .options(selectinload(FinancialMetric.source))
        .where(*filters)
        .order_by(
            FinancialMetric.period_end.desc(),
            FinancialMetric.metric_key.asc(),
            FinancialMetric.revision_number.desc(),
        )
        .limit(limit)
        .offset(offset)
    ).all()

    return PaginatedResponse(
        items=[FinancialMetricResponse.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )
