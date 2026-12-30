"""Ingestion service handling provenance, duplicate detection, and revision chaining."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ingestion.exceptions import (
    DataValidationError,
    DuplicateSourceError,
    RevisionConflictError,
)
from app.ingestion.schemas import (
    IngestionResult,
    NormalizedMetricInput,
    NormalizedStatementInput,
    ProvenanceInput,
)
from app.ingestion.validation import validate_metric_input, validate_statement_input
from app.models.data_source import DataSource
from app.models.financial_metric import FinancialMetric
from app.models.financial_statement import FinancialStatement


def _serialize_line_items(line_items: dict[str, Decimal | None]) -> dict[str, str | None]:
    """Serialize Decimals as exact strings while strictly preserving None (never 0)."""
    return {key: (None if value is None else str(value)) for key, value in line_items.items()}


class IngestionService:
    """Persists validated financial statements and metrics with immutable revision history."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create_source(self, provenance: ProvenanceInput) -> DataSource:
        """Create a provenance record, rejecting duplicate (provider, doc_id, revision)."""
        if provenance.original_document_id is not None:
            existing = self._db.scalar(
                select(DataSource).where(
                    DataSource.provider_name == provenance.provider_name.strip(),
                    DataSource.original_document_id == provenance.original_document_id,
                    DataSource.data_revision == provenance.data_revision,
                )
            )
            if existing is not None:
                raise DuplicateSourceError(
                    f"Duplicate source record for provider='{provenance.provider_name}', "
                    f"document='{provenance.original_document_id}', "
                    f"revision={provenance.data_revision}."
                )

        source = DataSource(
            provider_name=provenance.provider_name.strip(),
            source_type=provenance.source_type,
            source_url=provenance.source_url,
            document_reference=provenance.document_reference,
            original_document_id=provenance.original_document_id,
            retrieved_at=provenance.retrieved_at,
            published_at=provenance.published_at,
            data_revision=provenance.data_revision,
            verification_status=provenance.verification_status,
            licensing_status=provenance.licensing_status,
            attribution_notes=provenance.attribution_notes,
            content_sha256=provenance.content_sha256,
        )
        self._db.add(source)
        try:
            self._db.flush()
        except IntegrityError as exc:
            self._db.rollback()
            raise DuplicateSourceError(
                f"Duplicate source record for provider='{provenance.provider_name}', "
                f"document='{provenance.original_document_id}', "
                f"revision={provenance.data_revision}."
            ) from exc
        return source

    def ingest_statement(self, payload: NormalizedStatementInput) -> IngestionResult:
        """Validate and persist a financial statement revision without overwriting history."""
        validate_statement_input(payload)

        latest = self._db.scalar(
            select(FinancialStatement)
            .where(
                FinancialStatement.company_id == payload.company_id,
                FinancialStatement.statement_type == payload.statement_type,
                FinancialStatement.reporting_basis == payload.reporting_basis,
                FinancialStatement.period_start == payload.period_start,
                FinancialStatement.period_end == payload.period_end,
                FinancialStatement.is_latest.is_(True),
            )
            .order_by(FinancialStatement.revision_number.desc())
        )

        supersedes_id = None
        if latest is not None:
            if payload.revision_number <= latest.revision_number:
                raise RevisionConflictError(
                    f"Statement revision {payload.revision_number} conflicts with existing "
                    f"latest revision {latest.revision_number}."
                )
            latest.is_latest = False
            # Flush update before inserting the new is_latest=True row so partial unique
            # indexes remain satisfied on both PostgreSQL and SQLite.
            self._db.flush()
            supersedes_id = latest.id

        source = self.create_source(payload.provenance)

        record = FinancialStatement(
            company_id=payload.company_id,
            source_id=source.id,
            statement_type=payload.statement_type,
            reporting_basis=payload.reporting_basis,
            fiscal_year=payload.fiscal_year,
            fiscal_quarter=payload.fiscal_quarter,
            period_start=payload.period_start,
            period_end=payload.period_end,
            reporting_date=payload.reporting_date,
            currency=payload.currency.upper(),
            unit_scale=payload.unit_scale,
            revision_number=payload.revision_number,
            is_latest=True,
            supersedes_id=supersedes_id,
            line_items=_serialize_line_items(payload.line_items),
        )
        self._db.add(record)
        try:
            self._db.flush()
        except IntegrityError as exc:
            self._db.rollback()
            raise RevisionConflictError(
                f"Concurrent or conflicting statement revision {payload.revision_number}."
            ) from exc

        return IngestionResult(
            record_id=record.id,
            source_id=source.id,
            revision_number=record.revision_number,
            supersedes_id=supersedes_id,
        )

    def ingest_metric(self, payload: NormalizedMetricInput) -> IngestionResult:
        """Validate and persist a financial metric revision without overwriting history."""
        validate_metric_input(payload)

        if payload.statement_id is not None:
            linked_stmt = self._db.get(FinancialStatement, payload.statement_id)
            if linked_stmt is None:
                raise DataValidationError(
                    f"Referenced statement_id '{payload.statement_id}' does not exist."
                )
            if linked_stmt.company_id != payload.company_id:
                raise DataValidationError("Referenced statement_id belongs to a different company.")
            if linked_stmt.reporting_basis != payload.reporting_basis:
                raise DataValidationError(
                    "Referenced statement_id has a different reporting_basis "
                    f"('{linked_stmt.reporting_basis.value}' vs "
                    f"'{payload.reporting_basis.value}')."
                )

        latest = self._db.scalar(
            select(FinancialMetric)
            .where(
                FinancialMetric.company_id == payload.company_id,
                FinancialMetric.metric_key == payload.metric_key,
                FinancialMetric.reporting_basis == payload.reporting_basis,
                FinancialMetric.period_start == payload.period_start,
                FinancialMetric.period_end == payload.period_end,
                FinancialMetric.is_latest.is_(True),
            )
            .order_by(FinancialMetric.revision_number.desc())
        )

        supersedes_id = None
        if latest is not None:
            if payload.revision_number <= latest.revision_number:
                raise RevisionConflictError(
                    f"Metric revision {payload.revision_number} conflicts with existing "
                    f"latest revision {latest.revision_number}."
                )
            latest.is_latest = False
            # Flush update before inserting the new is_latest=True row so partial unique
            # indexes remain satisfied on both PostgreSQL and SQLite.
            self._db.flush()
            supersedes_id = latest.id

        source = self.create_source(payload.provenance)

        record = FinancialMetric(
            company_id=payload.company_id,
            source_id=source.id,
            statement_id=payload.statement_id,
            metric_key=payload.metric_key.strip(),
            metric_value=payload.metric_value,
            fiscal_year=payload.fiscal_year,
            fiscal_quarter=payload.fiscal_quarter,
            period_start=payload.period_start,
            period_end=payload.period_end,
            reporting_basis=payload.reporting_basis,
            currency=payload.currency.upper() if payload.currency is not None else None,
            unit_scale=payload.unit_scale,
            revision_number=payload.revision_number,
            is_latest=True,
            supersedes_id=supersedes_id,
            data_quality_status=payload.data_quality_status,
            formula_version=payload.formula_version,
            input_references=payload.input_references,
        )
        self._db.add(record)
        try:
            self._db.flush()
        except IntegrityError as exc:
            self._db.rollback()
            raise RevisionConflictError(
                f"Concurrent or conflicting metric revision {payload.revision_number}."
            ) from exc

        return IngestionResult(
            record_id=record.id,
            source_id=source.id,
            revision_number=record.revision_number,
            supersedes_id=supersedes_id,
        )
