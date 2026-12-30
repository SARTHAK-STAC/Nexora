"""Financial metric ORM model using exact NUMERIC precision and source provenance."""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.db.base import Base
from app.models.enums import DataQualityStatus, ReportingBasis, UnitScale

JSONType = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    return datetime.now(UTC)


class FinancialMetric(Base):
    """Stores a single reported, calculated, or revised financial metric with full lineage.

    `metric_value` uses exact NUMERIC(24, 6) and strictly preserves NULL distinct from 0.
    """

    __tablename__ = "financial_metrics"
    __table_args__ = (
        UniqueConstraint(
            "company_id",
            "metric_key",
            "reporting_basis",
            "period_start",
            "period_end",
            "revision_number",
            name="uq_fin_metric_company_key_basis_period_rev",
        ),
        CheckConstraint("fiscal_year BETWEEN 1900 AND 2200", name="fiscal_year_range"),
        CheckConstraint(
            "fiscal_quarter IS NULL OR fiscal_quarter BETWEEN 1 AND 4",
            name="fiscal_quarter_range",
        ),
        CheckConstraint("period_end >= period_start", name="period_dates_ordered"),
        CheckConstraint("revision_number >= 1", name="revision_number_positive"),
        Index(
            "ix_fin_metric_lookup",
            "company_id",
            "metric_key",
            "reporting_basis",
            "is_latest",
            "period_end",
        ),
        Index(
            "uq_fin_metric_single_latest",
            "company_id",
            "metric_key",
            "reporting_basis",
            "period_start",
            "period_end",
            unique=True,
            postgresql_where=text("is_latest = true"),
            sqlite_where=text("is_latest = 1"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("companies.id", ondelete="RESTRICT"),
        nullable=False,
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("data_sources.id", ondelete="RESTRICT"),
        nullable=False,
    )
    statement_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("financial_statements.id", ondelete="SET NULL"),
        nullable=True,
    )
    metric_key: Mapped[str] = mapped_column(String(64), nullable=False)
    metric_value: Mapped[Decimal | None] = mapped_column(Numeric(24, 6), nullable=True)
    fiscal_year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    fiscal_quarter: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    reporting_basis: Mapped[ReportingBasis] = mapped_column(
        Enum(ReportingBasis, name="reporting_basis_enum", native_enum=False, validate_strings=True),
        nullable=False,
    )
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    unit_scale: Mapped[UnitScale] = mapped_column(
        Enum(UnitScale, name="unit_scale_enum", native_enum=False, validate_strings=True),
        nullable=False,
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_latest: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    supersedes_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("financial_metrics.id", ondelete="SET NULL"),
        nullable=True,
    )
    data_quality_status: Mapped[DataQualityStatus] = mapped_column(
        Enum(
            DataQualityStatus,
            name="data_quality_status_enum",
            native_enum=False,
            validate_strings=True,
        ),
        nullable=False,
        default=DataQualityStatus.REPORTED,
    )
    formula_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    input_references: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
    )

    company: Mapped["Company"] = relationship(back_populates="metrics")  # type: ignore[name-defined]  # noqa: F821
    source: Mapped["DataSource"] = relationship(back_populates="metrics")  # type: ignore[name-defined]  # noqa: F821
    statement: Mapped["FinancialStatement | None"] = relationship(back_populates="metrics")  # type: ignore[name-defined]  # noqa: F821
