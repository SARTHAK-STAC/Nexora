"""Normalized Pydantic schemas for provider-neutral ingestion payloads."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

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


class ProvenanceInput(BaseModel):
    """Authoritative source metadata required for every ingested financial record."""

    model_config = ConfigDict(extra="forbid")

    provider_name: str = Field(min_length=1, max_length=128)
    source_type: SourceType
    source_url: str | None = None
    document_reference: str | None = Field(default=None, max_length=255)
    original_document_id: str | None = Field(default=None, max_length=255)
    retrieved_at: datetime
    published_at: datetime | None = None
    data_revision: int = Field(default=1, ge=1)
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    licensing_status: LicensingStatus = LicensingStatus.PENDING_REVIEW
    attribution_notes: str | None = None
    content_sha256: str | None = Field(default=None, max_length=64)


class NormalizedCompanyInput(BaseModel):
    """Normalized company identity input."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=255)
    nse_symbol: str | None = Field(default=None, max_length=32)
    bse_security_code: str | None = Field(default=None, max_length=16)
    isin: str | None = Field(default=None, max_length=12)
    sector: str | None = Field(default=None, max_length=128)
    industry: str | None = Field(default=None, max_length=128)
    listing_status: ListingStatus = ListingStatus.ACTIVE


class NormalizedStatementInput(BaseModel):
    """Normalized financial statement record preserving exact values and NULLs."""

    model_config = ConfigDict(extra="forbid")

    company_id: uuid.UUID
    statement_type: StatementType
    reporting_basis: ReportingBasis
    fiscal_year: int
    fiscal_quarter: int | None = None
    period_start: date
    period_end: date
    reporting_date: date | None = None
    currency: str = Field(default="INR", max_length=3)
    unit_scale: UnitScale
    revision_number: int = Field(default=1, ge=1)
    line_items: dict[str, Decimal | None]
    provenance: ProvenanceInput


class NormalizedMetricInput(BaseModel):
    """Normalized financial metric input with exact Decimal precision and provenance."""

    model_config = ConfigDict(extra="forbid")

    company_id: uuid.UUID
    statement_id: uuid.UUID | None = None
    metric_key: str = Field(min_length=1, max_length=64)
    metric_value: Decimal | None = None
    fiscal_year: int
    fiscal_quarter: int | None = None
    period_start: date
    period_end: date
    reporting_basis: ReportingBasis
    currency: str | None = Field(default="INR", max_length=3)
    unit_scale: UnitScale
    revision_number: int = Field(default=1, ge=1)
    data_quality_status: DataQualityStatus = DataQualityStatus.REPORTED
    formula_version: str | None = Field(default=None, max_length=64)
    input_references: dict[str, Any] | None = None
    provenance: ProvenanceInput


class IngestionResult(BaseModel):
    """Structured summary returned after ingesting a record."""

    record_id: uuid.UUID
    source_id: uuid.UUID
    revision_number: int
    supersedes_id: uuid.UUID | None = None
