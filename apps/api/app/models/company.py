"""Canonical Company ORM model."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import CheckConstraint, DateTime, Enum, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.db.base import Base
from app.models.enums import ListingStatus


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Company(Base):
    """Canonical representation of an NSE/BSE listed corporate entity."""

    __tablename__ = "companies"
    __table_args__ = (
        CheckConstraint(
            "nse_symbol IS NOT NULL OR bse_security_code IS NOT NULL OR isin IS NOT NULL",
            name="at_least_one_identifier",
        ),
        Index("ix_companies_name", "name"),
        Index("ix_companies_sector", "sector"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    nse_symbol: Mapped[str | None] = mapped_column(String(32), unique=True, nullable=True)
    bse_security_code: Mapped[str | None] = mapped_column(String(16), unique=True, nullable=True)
    isin: Mapped[str | None] = mapped_column(String(12), unique=True, nullable=True)
    sector: Mapped[str | None] = mapped_column(String(128), nullable=True)
    industry: Mapped[str | None] = mapped_column(String(128), nullable=True)
    listing_status: Mapped[ListingStatus] = mapped_column(
        Enum(ListingStatus, name="listing_status_enum", native_enum=False, validate_strings=True),
        nullable=False,
        default=ListingStatus.ACTIVE,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
    )

    statements: Mapped[list["FinancialStatement"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="company",
    )
    metrics: Mapped[list["FinancialMetric"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="company",
    )
