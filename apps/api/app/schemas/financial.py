"""Response and request Pydantic contracts for Task 003A financial endpoints."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import (
    DataQualityStatus,
    LicensingStatus,
    ListingStatus,
    ReportingBasis,
    SourceType,
    StatementType,
    UnitScale,
    VerificationStatus,
)


class PaginatedResponse[T](BaseModel):
    """Consistent paginated list envelope."""

    items: list[T]
    total: int
    limit: int
    offset: int


class CompanyCreateRequest(BaseModel):
    """Payload to register a canonical company record."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=255)
    nse_symbol: str | None = Field(default=None, max_length=32)
    bse_security_code: str | None = Field(default=None, max_length=16)
    isin: str | None = Field(default=None, max_length=12)
    sector: str | None = Field(default=None, max_length=128)
    industry: str | None = Field(default=None, max_length=128)
    listing_status: ListingStatus = ListingStatus.ACTIVE

    @model_validator(mode="after")
    def validate_and_normalize_identifiers(self) -> "CompanyCreateRequest":
        self.name = self.name.strip()
        if not self.name:
            raise ValueError("Company name cannot be blank.")
        self.nse_symbol = self.nse_symbol.strip().upper() if self.nse_symbol else None
        self.bse_security_code = self.bse_security_code.strip() if self.bse_security_code else None
        self.isin = self.isin.strip().upper() if self.isin else None

        if not any((self.nse_symbol, self.bse_security_code, self.isin)):
            raise ValueError(
                "Provide at least one identifier: nse_symbol, bse_security_code, or isin."
            )
        return self


class CompanyResponse(BaseModel):
    """Public API representation of a company."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    nse_symbol: str | None
    bse_security_code: str | None
    isin: str | None
    sector: str | None
    industry: str | None
    listing_status: ListingStatus
    created_at: datetime
    updated_at: datetime


class DataSourceSummary(BaseModel):
    """Compact provenance metadata attached to financial statement/metric responses."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider_name: str
    source_type: SourceType
    source_url: str | None
    document_reference: str | None
    original_document_id: str | None
    retrieved_at: datetime
    published_at: datetime | None
    data_revision: int
    verification_status: VerificationStatus
    licensing_status: LicensingStatus
    attribution_notes: str | None


class FinancialStatementResponse(BaseModel):
    """Public API representation of a stored financial statement."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    statement_type: StatementType
    reporting_basis: ReportingBasis
    fiscal_year: int
    fiscal_quarter: int | None
    period_start: date
    period_end: date
    reporting_date: date | None
    currency: str
    unit_scale: UnitScale
    revision_number: int
    is_latest: bool
    supersedes_id: uuid.UUID | None
    line_items: dict[str, Any]
    source: DataSourceSummary
    created_at: datetime


class FinancialMetricResponse(BaseModel):
    """Public API representation of a stored financial metric."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    statement_id: uuid.UUID | None
    metric_key: str
    metric_value: Decimal | None
    fiscal_year: int
    fiscal_quarter: int | None
    period_start: date
    period_end: date
    reporting_basis: ReportingBasis
    currency: str | None
    unit_scale: UnitScale
    revision_number: int
    is_latest: bool
    supersedes_id: uuid.UUID | None
    data_quality_status: DataQualityStatus
    formula_version: str | None
    input_references: dict[str, Any] | None
    source: DataSourceSummary
    created_at: datetime
