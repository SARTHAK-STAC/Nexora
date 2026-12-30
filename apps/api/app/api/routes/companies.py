"""Versioned company registration, listing, and retrieval endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.company import Company
from app.models.enums import ListingStatus
from app.schemas.financial import CompanyCreateRequest, CompanyResponse, PaginatedResponse

router = APIRouter(prefix="/companies", tags=["companies"])


@router.post(
    "",
    response_model=CompanyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a canonical company (development only; unauthenticated)",
    description=(
        "Creates a company record while enforcing unique exchange identifiers. "
        "SECURITY NOTE: This endpoint is currently unauthenticated and must NOT be "
        "exposed publicly in production until authentication and authorization are added."
    ),
)
def create_company(
    payload: CompanyCreateRequest,
    db: Session = Depends(get_db),  # noqa: B008
) -> CompanyResponse:
    """Create a company record while enforcing unique exchange identifiers.

    Not safe for public production exposure until authentication is implemented.
    """
    company = Company(
        name=payload.name,
        nse_symbol=payload.nse_symbol,
        bse_security_code=payload.bse_security_code,
        isin=payload.isin,
        sector=payload.sector,
        industry=payload.industry,
        listing_status=payload.listing_status,
    )
    db.add(company)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A company with the same NSE symbol, BSE security code, or ISIN already exists.",
        ) from exc
    db.refresh(company)
    return CompanyResponse.model_validate(company)


@router.get(
    "",
    response_model=PaginatedResponse[CompanyResponse],
    summary="List registered companies",
)
def list_companies(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    listing_status: ListingStatus | None = None,
    sector: str | None = None,
    db: Session = Depends(get_db),  # noqa: B008
) -> PaginatedResponse[CompanyResponse]:
    """Return a paginated list of canonical companies."""
    filters = []
    if listing_status is not None:
        filters.append(Company.listing_status == listing_status)
    if sector is not None and sector.strip():
        filters.append(Company.sector == sector.strip())

    total = db.scalar(select(func.count(Company.id)).where(*filters)) or 0
    rows = db.scalars(
        select(Company).where(*filters).order_by(Company.name.asc()).limit(limit).offset(offset)
    ).all()

    return PaginatedResponse(
        items=[CompanyResponse.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{company_id}",
    response_model=CompanyResponse,
    summary="Retrieve a company by internal UUID",
)
def get_company(
    company_id: uuid.UUID,
    db: Session = Depends(get_db),  # noqa: B008
) -> CompanyResponse:
    """Retrieve a single company record or return 404."""
    company = db.get(Company, company_id)
    if company is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found.")
    return CompanyResponse.model_validate(company)
