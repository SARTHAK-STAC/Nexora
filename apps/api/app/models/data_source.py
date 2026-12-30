"""Data source and provenance ORM model."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.db.base import Base
from app.models.enums import LicensingStatus, SourceType, VerificationStatus


def _utcnow() -> datetime:
    return datetime.now(UTC)


class DataSource(Base):
    """Authoritative provenance record for ingested financial statements and metrics."""

    __tablename__ = "data_sources"
    __table_args__ = (
        UniqueConstraint(
            "provider_name",
            "original_document_id",
            "data_revision",
            name="uq_data_sources_provider_doc_rev",
        ),
        CheckConstraint("data_revision >= 1", name="data_revision_positive"),
        Index("ix_data_sources_provider_name", "provider_name"),
        Index("ix_data_sources_licensing_status", "licensing_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    provider_name: Mapped[str] = mapped_column(String(128), nullable=False)
    source_type: Mapped[SourceType] = mapped_column(
        Enum(SourceType, name="source_type_enum", native_enum=False, validate_strings=True),
        nullable=False,
    )
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    document_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    original_document_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    data_revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        Enum(
            VerificationStatus,
            name="verification_status_enum",
            native_enum=False,
            validate_strings=True,
        ),
        nullable=False,
        default=VerificationStatus.UNVERIFIED,
    )
    licensing_status: Mapped[LicensingStatus] = mapped_column(
        Enum(
            LicensingStatus,
            name="licensing_status_enum",
            native_enum=False,
            validate_strings=True,
        ),
        nullable=False,
        default=LicensingStatus.PENDING_REVIEW,
    )
    attribution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
    )

    statements: Mapped[list["FinancialStatement"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="source",
    )
    metrics: Mapped[list["FinancialMetric"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="source",
    )
