"""Versioned endpoint to invoke the deterministic financial calculation engine."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.financial.persistence import calculate_company_metrics
from app.financial.schemas import CalculationBatchResult
from app.models.company import Company
from app.models.enums import ReportingBasis

router = APIRouter(prefix="/companies/{company_id}", tags=["calculations"])


class CalculationRequest(BaseModel):
    """Explicit calculation request requiring a single reporting basis."""

    model_config = ConfigDict(extra="forbid")

    reporting_basis: ReportingBasis
    fiscal_year: int | None = None
    fiscal_quarter: int | None = None
    persist: bool = False


@router.post(
    "/calculate",
    response_model=CalculationBatchResult,
    summary="Run deterministic financial calculations (unauthenticated; internal/dev)",
    description=(
        "Computes fundamental financial metrics using the latest verified statements for a "
        "single reporting basis (standalone or consolidated). "
        "SECURITY NOTE: Authentication is not implemented yet; do not expose this write-capable "
        "endpoint publicly in production."
    ),
)
def run_company_calculations(
    company_id: uuid.UUID,
    payload: CalculationRequest,
    db: Session = Depends(get_db),  # noqa: B008
) -> CalculationBatchResult:
    """Execute deterministic Decimal calculations for an existing company."""
    if db.get(Company, company_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found.")

    if payload.fiscal_quarter is not None and not (1 <= payload.fiscal_quarter <= 4):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="fiscal_quarter must be between 1 and 4.",
        )

    return calculate_company_metrics(
        db,
        company_id=company_id,
        reporting_basis=payload.reporting_basis,
        fiscal_year=payload.fiscal_year,
        fiscal_quarter=payload.fiscal_quarter,
        persist=payload.persist,
    )
