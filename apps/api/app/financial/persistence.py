"""Database persistence adapter for calculated financial metrics."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.financial.calculator import FinancialCalculator
from app.financial.schemas import CalculationBatchResult, StatementSnapshot
from app.models.enums import DataQualityStatus, ReportingBasis
from app.models.financial_metric import FinancialMetric
from app.models.financial_statement import FinancialStatement


def _to_snapshot(stmt: FinancialStatement) -> StatementSnapshot:
    return StatementSnapshot(
        id=stmt.id,
        company_id=stmt.company_id,
        source_id=stmt.source_id,
        statement_type=stmt.statement_type,
        reporting_basis=stmt.reporting_basis,
        fiscal_year=stmt.fiscal_year,
        fiscal_quarter=stmt.fiscal_quarter,
        period_start=stmt.period_start,
        period_end=stmt.period_end,
        currency=stmt.currency,
        unit_scale=stmt.unit_scale,
        revision_number=stmt.revision_number,
        is_latest=stmt.is_latest,
        line_items=stmt.line_items,
    )


def calculate_company_metrics(
    db: Session,
    *,
    company_id: uuid.UUID,
    reporting_basis: ReportingBasis,
    fiscal_year: int | None = None,
    fiscal_quarter: int | None = None,
    persist: bool = False,
) -> CalculationBatchResult:
    """Load latest verified statements, run FinancialCalculator, and optionally persist results."""
    rows = db.scalars(
        select(FinancialStatement).where(
            FinancialStatement.company_id == company_id,
            FinancialStatement.reporting_basis == reporting_basis,
            FinancialStatement.is_latest.is_(True),
        )
    ).all()
    snapshots = [_to_snapshot(row) for row in rows]

    batch = FinancialCalculator().calculate(
        company_id=company_id,
        reporting_basis=reporting_basis,
        statements=snapshots,
        fiscal_year=fiscal_year,
        fiscal_quarter=fiscal_quarter,
    )

    if persist:
        for res in batch.calculated:
            if res.source_id is None or res.value is None:
                continue
            latest = db.scalar(
                select(FinancialMetric)
                .where(
                    FinancialMetric.company_id == company_id,
                    FinancialMetric.metric_key == res.metric_key,
                    FinancialMetric.reporting_basis == res.reporting_basis,
                    FinancialMetric.period_start == res.period_start,
                    FinancialMetric.period_end == res.period_end,
                    FinancialMetric.is_latest.is_(True),
                )
                .order_by(FinancialMetric.revision_number.desc())
            )
            supersedes_id = None
            next_revision = 1
            if latest is not None:
                latest.is_latest = False
                db.flush()
                supersedes_id = latest.id
                next_revision = latest.revision_number + 1

            metric = FinancialMetric(
                company_id=company_id,
                source_id=res.source_id,
                statement_id=res.source_statement_id,
                metric_key=res.metric_key,
                metric_value=res.value,
                fiscal_year=res.fiscal_year,
                fiscal_quarter=res.fiscal_quarter,
                period_start=res.period_start,
                period_end=res.period_end,
                reporting_basis=res.reporting_basis,
                currency=res.currency,
                unit_scale=res.unit_scale,
                revision_number=next_revision,
                is_latest=True,
                supersedes_id=supersedes_id,
                data_quality_status=DataQualityStatus.CALCULATED,
                formula_version=res.formula_version,
                input_references={
                    **res.input_references,
                    "calculated_at": batch.calculated_at.isoformat(),
                    **({"warnings": res.warnings} if res.warnings else {}),
                },
            )
            db.add(metric)
            db.flush()

        # Supersede previously calculated latest metrics that became unavailable after revision.
        for res in batch.unavailable:
            if res.source_id is None:
                continue
            stale = db.scalar(
                select(FinancialMetric)
                .where(
                    FinancialMetric.company_id == company_id,
                    FinancialMetric.metric_key == res.metric_key,
                    FinancialMetric.reporting_basis == res.reporting_basis,
                    FinancialMetric.period_start == res.period_start,
                    FinancialMetric.period_end == res.period_end,
                    FinancialMetric.data_quality_status == DataQualityStatus.CALCULATED,
                    FinancialMetric.is_latest.is_(True),
                )
                .order_by(FinancialMetric.revision_number.desc())
            )
            if stale is None:
                continue
            stale.is_latest = False
            db.flush()
            superseded_marker = FinancialMetric(
                company_id=company_id,
                source_id=res.source_id,
                statement_id=res.source_statement_id,
                metric_key=res.metric_key,
                metric_value=None,
                fiscal_year=res.fiscal_year,
                fiscal_quarter=res.fiscal_quarter,
                period_start=res.period_start,
                period_end=res.period_end,
                reporting_basis=res.reporting_basis,
                currency=res.currency,
                unit_scale=res.unit_scale,
                revision_number=stale.revision_number + 1,
                is_latest=True,
                supersedes_id=stale.id,
                data_quality_status=DataQualityStatus.MISSING,
                formula_version=res.formula_version,
                input_references={
                    **res.input_references,
                    "unavailable_reason": res.reason.value if res.reason else None,
                    "unavailable_detail": res.reason_detail,
                    "calculated_at": batch.calculated_at.isoformat(),
                },
            )
            db.add(superseded_marker)
            db.flush()
        db.commit()

    return batch
