"""Financial statement ORM model with revision preservation and strict scope separation."""

import uuid
from datetime import UTC, date, datetime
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
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.db.base import Base
from app.models.enums import ReportingBasis, StatementType, UnitScale

JSONType = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    return datetime.now(UTC)


class FinancialStatement(Base):
    """Stores annual or quarterly financial statements with immutable revision history.

    Line items map canonical keys to decimal strings or explicit None (never coerced to 0).
    """

    __tablename__ = "financial_statements"
    __table_args__ = (
        UniqueConstraint(
            "company_id",
            "statement_type",
            "reporting_basis",
            "period_start",
            "period_end",
            "revision_number",
            name="uq_fin_stmt_company_type_basis_period_rev",
        ),
        CheckConstraint("fiscal_year BETWEEN 1900 AND 2200", name="fiscal_year_range"),
        CheckConstraint(
            "fiscal_quarter IS NULL OR fiscal_quarter BETWEEN 1 AND 4",
            name="fiscal_quarter_range",
        ),
        CheckConstraint("period_end >= period_start", name="period_dates_ordered"),
        CheckConstraint("revision_number >= 1", name="revision_number_positive"),
        Index(
            "ix_fin_stmt_lookup",
            "company_id",
            "statement_type",
            "reporting_basis",
            "is_latest",
            "period_end",
        ),
        Index(
            "uq_fin_stmt_single_latest",
            "company_id",
            "statement_type",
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
    statement_type: Mapped[StatementType] = mapped_column(
        Enum(StatementType, name="statement_type_enum", native_enum=False, validate_strings=True),
        nullable=False,
    )
    reporting_basis: Mapped[ReportingBasis] = mapped_column(
        Enum(ReportingBasis, name="reporting_basis_enum", native_enum=False, validate_strings=True),
        nullable=False,
    )
    fiscal_year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    fiscal_quarter: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    reporting_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    unit_scale: Mapped[UnitScale] = mapped_column(
        Enum(UnitScale, name="unit_scale_enum", native_enum=False, validate_strings=True),
        nullable=False,
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_latest: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    supersedes_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("financial_statements.id", ondelete="SET NULL"),
        nullable=True,
    )
    line_items: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
    )

    company: Mapped["Company"] = relationship(back_populates="statements")  # type: ignore[name-defined]  # noqa: F821
    source: Mapped["DataSource"] = relationship(back_populates="statements")  # type: ignore[name-defined]  # noqa: F821
    metrics: Mapped[list["FinancialMetric"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="statement",
    )
