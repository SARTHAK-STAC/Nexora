"""Comprehensive tests for Task 003A financial data foundation.

All inputs in this module are explicitly synthetic test fixtures — never real
company or market data.
"""

import uuid
from collections.abc import Generator
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import StaticPool, create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.base import Base
from app.db.session import get_db
from app.ingestion.base import FinancialDataProvider
from app.ingestion.exceptions import (
    DataValidationError,
    DuplicateSourceError,
    ProviderNotFoundError,
    RevisionConflictError,
)
from app.ingestion.registry import ProviderRegistry
from app.ingestion.schemas import (
    NormalizedCompanyInput,
    NormalizedMetricInput,
    NormalizedStatementInput,
    ProvenanceInput,
)
from app.ingestion.service import IngestionService
from app.ingestion.validation import (
    validate_company,
    validate_decimal_value,
    validate_metric_input,
    validate_statement_input,
)
from app.main import create_app
from app.models import Company, DataSource, FinancialMetric, FinancialStatement
from app.models.enums import (
    DataQualityStatus,
    LicensingStatus,
    ReportingBasis,
    SourceType,
    StatementType,
    UnitScale,
    VerificationStatus,
)


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    """Provide an isolated in-memory database session with all schema tables."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def api_client(db_session: Session) -> Generator[TestClient, None, None]:
    """FastAPI test client wired to the isolated test database session."""
    settings = Settings(
        _env_file=None,
        APP_ENV="test",
        DATABASE_URL="postgresql+psycopg://nexora:test@localhost:5432/nexora_test",
    )
    app = create_app(settings)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client


def _synthetic_provenance(
    doc_id: str = "SYNTH-DOC-001",
    revision: int = 1,
    retrieved_at: datetime | None = None,
) -> ProvenanceInput:
    return ProvenanceInput(
        provider_name="synthetic_fixture_provider",
        source_type=SourceType.SYNTHETIC_TEST_FIXTURE,
        source_url="https://example.invalid/synthetic-fixture",
        document_reference=f"REF-{doc_id}",
        original_document_id=doc_id,
        retrieved_at=retrieved_at or datetime(2026, 12, 30, 8, 0, tzinfo=UTC),
        published_at=datetime(2026, 5, 1, 10, 0, tzinfo=UTC),
        data_revision=revision,
        verification_status=VerificationStatus.UNVERIFIED,
        licensing_status=LicensingStatus.SYNTHETIC_ONLY,
        attribution_notes="Synthetic test fixture only; not real financial data.",
    )


def _create_synthetic_company(db: Session) -> Company:
    company = Company(
        name="Synthetic Manufacturing Co Ltd",
        nse_symbol="SYNTHMFG",
        bse_security_code="999001",
        isin="IN0000000001",
        sector="Industrials",
        industry="Synthetic Machinery",
    )
    db.add(company)
    db.commit()
    db.refresh(company)
    return company


def test_company_uniqueness_and_identifier_constraint(db_session: Session) -> None:
    _create_synthetic_company(db_session)

    # Duplicate NSE symbol must fail.
    dup = Company(name="Other Synthetic Co", nse_symbol="SYNTHMFG")
    db_session.add(dup)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Missing all identifiers must fail DB check constraint.
    orphan = Company(name="No Identifier Co")
    db_session.add(orphan)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_validation_rejects_invalid_company_and_periods() -> None:
    with pytest.raises(DataValidationError, match="at least one identifier"):
        validate_company(NormalizedCompanyInput(name="No ID Co"))

    company_id = uuid.uuid4()

    with pytest.raises(DataValidationError, match="period_end"):
        validate_statement_input(
            NormalizedStatementInput(
                company_id=company_id,
                statement_type=StatementType.INCOME_STATEMENT,
                reporting_basis=ReportingBasis.CONSOLIDATED,
                fiscal_year=2025,
                period_start=date(2025, 3, 31),
                period_end=date(2024, 4, 1),
                currency="INR",
                unit_scale=UnitScale.INR_CRORE,
                line_items={"revenue": Decimal("100.00")},
                provenance=_synthetic_provenance(),
            )
        )

    with pytest.raises(DataValidationError, match="reporting_date"):
        validate_statement_input(
            NormalizedStatementInput(
                company_id=company_id,
                statement_type=StatementType.INCOME_STATEMENT,
                reporting_basis=ReportingBasis.CONSOLIDATED,
                fiscal_year=2025,
                period_start=date(2024, 4, 1),
                period_end=date(2025, 3, 31),
                reporting_date=date(2024, 3, 15),
                currency="INR",
                unit_scale=UnitScale.INR_CRORE,
                line_items={"revenue": Decimal("100.00")},
                provenance=_synthetic_provenance(),
            )
        )

    with pytest.raises(DataValidationError, match="fiscal_quarter"):
        validate_metric_input(
            NormalizedMetricInput(
                company_id=company_id,
                metric_key="synthetic_revenue",
                metric_value=Decimal("10.0"),
                fiscal_year=2025,
                fiscal_quarter=5,
                period_start=date(2024, 4, 1),
                period_end=date(2024, 6, 30),
                reporting_basis=ReportingBasis.STANDALONE,
                unit_scale=UnitScale.INR_CRORE,
                provenance=_synthetic_provenance(),
            )
        )

    with pytest.raises(DataValidationError, match="Unsupported currency"):
        validate_statement_input(
            NormalizedStatementInput(
                company_id=company_id,
                statement_type=StatementType.BALANCE_SHEET,
                reporting_basis=ReportingBasis.STANDALONE,
                fiscal_year=2025,
                period_start=date(2024, 4, 1),
                period_end=date(2025, 3, 31),
                currency="XYZ",
                unit_scale=UnitScale.INR_CRORE,
                line_items={"total_assets": Decimal("500.00")},
                provenance=_synthetic_provenance(),
            )
        )

    with pytest.raises(ValidationError, match="finite number"):
        NormalizedMetricInput(
            company_id=company_id,
            metric_key="synthetic_metric",
            metric_value=Decimal("NaN"),
            fiscal_year=2025,
            period_start=date(2024, 4, 1),
            period_end=date(2025, 3, 31),
            reporting_basis=ReportingBasis.CONSOLIDATED,
            unit_scale=UnitScale.INR_CRORE,
            provenance=_synthetic_provenance(),
        )

    with pytest.raises(DataValidationError, match="finite decimal"):
        validate_decimal_value(Decimal("Infinity"), field_name="metric_value")

    with pytest.raises(DataValidationError, match="timezone-aware"):
        validate_metric_input(
            NormalizedMetricInput(
                company_id=company_id,
                metric_key="synthetic_metric",
                metric_value=Decimal("12.34"),
                fiscal_year=2025,
                period_start=date(2024, 4, 1),
                period_end=date(2025, 3, 31),
                reporting_basis=ReportingBasis.CONSOLIDATED,
                unit_scale=UnitScale.INR_CRORE,
                provenance=_synthetic_provenance(retrieved_at=datetime(2026, 12, 30, 8, 0)),
            )
        )


def test_standalone_consolidated_separation_and_null_vs_zero(db_session: Session) -> None:
    company = _create_synthetic_company(db_session)
    service = IngestionService(db_session)

    sa_stmt = service.ingest_statement(
        NormalizedStatementInput(
            company_id=company.id,
            statement_type=StatementType.INCOME_STATEMENT,
            reporting_basis=ReportingBasis.STANDALONE,
            fiscal_year=2025,
            period_start=date(2024, 4, 1),
            period_end=date(2025, 3, 31),
            currency="INR",
            unit_scale=UnitScale.INR_CRORE,
            line_items={"revenue": Decimal("100.25"), "other_income": None, "tax": Decimal("0")},
            provenance=_synthetic_provenance(doc_id="SYNTH-SA-FY25"),
        )
    )
    con_stmt = service.ingest_statement(
        NormalizedStatementInput(
            company_id=company.id,
            statement_type=StatementType.INCOME_STATEMENT,
            reporting_basis=ReportingBasis.CONSOLIDATED,
            fiscal_year=2025,
            period_start=date(2024, 4, 1),
            period_end=date(2025, 3, 31),
            currency="INR",
            unit_scale=UnitScale.INR_CRORE,
            line_items={"revenue": Decimal("250.50"), "other_income": Decimal("0"), "tax": None},
            provenance=_synthetic_provenance(doc_id="SYNTH-CON-FY25"),
        )
    )
    assert sa_stmt.record_id != con_stmt.record_id

    # Metric NULL vs zero strictly preserved.
    service.ingest_metric(
        NormalizedMetricInput(
            company_id=company.id,
            statement_id=sa_stmt.record_id,
            metric_key="synthetic_missing_metric",
            metric_value=None,
            fiscal_year=2025,
            period_start=date(2024, 4, 1),
            period_end=date(2025, 3, 31),
            reporting_basis=ReportingBasis.STANDALONE,
            unit_scale=UnitScale.INR_CRORE,
            data_quality_status=DataQualityStatus.MISSING,
            provenance=_synthetic_provenance(doc_id="SYNTH-M-NULL"),
        )
    )
    service.ingest_metric(
        NormalizedMetricInput(
            company_id=company.id,
            statement_id=sa_stmt.record_id,
            metric_key="synthetic_zero_metric",
            metric_value=Decimal("0.000000"),
            fiscal_year=2025,
            period_start=date(2024, 4, 1),
            period_end=date(2025, 3, 31),
            reporting_basis=ReportingBasis.STANDALONE,
            unit_scale=UnitScale.INR_CRORE,
            data_quality_status=DataQualityStatus.REPORTED,
            provenance=_synthetic_provenance(doc_id="SYNTH-M-ZERO"),
        )
    )
    db_session.commit()

    null_row = db_session.scalar(
        select(FinancialMetric).where(FinancialMetric.metric_key == "synthetic_missing_metric")
    )
    zero_row = db_session.scalar(
        select(FinancialMetric).where(FinancialMetric.metric_key == "synthetic_zero_metric")
    )
    assert null_row is not None and null_row.metric_value is None
    assert zero_row is not None and zero_row.metric_value == Decimal("0")

    sa_db = db_session.get(FinancialStatement, sa_stmt.record_id)
    assert sa_db is not None
    assert sa_db.line_items["other_income"] is None
    assert sa_db.line_items["tax"] == "0"
    assert len(company.statements) == 2
    assert len(company.metrics) == 2
    assert sa_db.source.licensing_status == LicensingStatus.SYNTHETIC_ONLY


def test_duplicate_source_and_revision_preservation(db_session: Session) -> None:
    company = _create_synthetic_company(db_session)
    service = IngestionService(db_session)

    r1 = service.ingest_statement(
        NormalizedStatementInput(
            company_id=company.id,
            statement_type=StatementType.CASH_FLOW,
            reporting_basis=ReportingBasis.CONSOLIDATED,
            fiscal_year=2025,
            period_start=date(2024, 4, 1),
            period_end=date(2025, 3, 31),
            currency="INR",
            unit_scale=UnitScale.INR_CRORE,
            revision_number=1,
            line_items={"operating_cash_flow": Decimal("80.00")},
            provenance=_synthetic_provenance(doc_id="SYNTH-CF-FY25", revision=1),
        )
    )
    db_session.commit()

    # Same revision number conflicts.
    with pytest.raises(RevisionConflictError):
        service.ingest_statement(
            NormalizedStatementInput(
                company_id=company.id,
                statement_type=StatementType.CASH_FLOW,
                reporting_basis=ReportingBasis.CONSOLIDATED,
                fiscal_year=2025,
                period_start=date(2024, 4, 1),
                period_end=date(2025, 3, 31),
                currency="INR",
                unit_scale=UnitScale.INR_CRORE,
                revision_number=1,
                line_items={"operating_cash_flow": Decimal("81.00")},
                provenance=_synthetic_provenance(doc_id="SYNTH-CF-FY25-B", revision=1),
            )
        )

    # Higher revision preserves v1 and chains supersedes_id.
    r2 = service.ingest_statement(
        NormalizedStatementInput(
            company_id=company.id,
            statement_type=StatementType.CASH_FLOW,
            reporting_basis=ReportingBasis.CONSOLIDATED,
            fiscal_year=2025,
            period_start=date(2024, 4, 1),
            period_end=date(2025, 3, 31),
            currency="INR",
            unit_scale=UnitScale.INR_CRORE,
            revision_number=2,
            line_items={"operating_cash_flow": Decimal("82.50")},
            provenance=_synthetic_provenance(doc_id="SYNTH-CF-FY25", revision=2),
        )
    )
    db_session.commit()

    assert r2.supersedes_id == r1.record_id
    stmt_v1 = db_session.get(FinancialStatement, r1.record_id)
    stmt_v2 = db_session.get(FinancialStatement, r2.record_id)
    assert stmt_v1 is not None and stmt_v1.is_latest is False
    assert stmt_v2 is not None and stmt_v2.is_latest is True

    # Duplicate source record (provider + doc_id + revision) is rejected.
    with pytest.raises(DuplicateSourceError):
        service.create_source(_synthetic_provenance(doc_id="SYNTH-CF-FY25", revision=2))


def test_provider_registry() -> None:
    class SyntheticProvider(FinancialDataProvider):
        @property
        def provider_name(self) -> str:
            return "Synthetic_Adapter"

        def fetch_companies(self) -> list[NormalizedCompanyInput]:
            return []

        def fetch_statements(self, _company_identifier: str) -> list[NormalizedStatementInput]:
            return []

        def fetch_metrics(self, _company_identifier: str) -> list[NormalizedMetricInput]:
            return []

    registry = ProviderRegistry()
    provider = SyntheticProvider()
    registry.register(provider)

    assert registry.list_names() == ["synthetic_adapter"]
    assert registry.get("synthetic_adapter") is provider
    with pytest.raises(ProviderNotFoundError):
        registry.get("nonexistent_provider")


def test_api_company_statement_and_metric_contracts(
    api_client: TestClient,
    db_session: Session,
) -> None:
    create_resp = api_client.post(
        "/api/v1/companies",
        json={
            "name": "Synthetic Infra Co Ltd",
            "nse_symbol": "synthinfra",
            "bse_security_code": "999100",
            "isin": "in0000000002",
            "sector": "Infrastructure",
        },
    )
    assert create_resp.status_code == 201
    company_data = create_resp.json()
    company_id = company_data["id"]
    assert company_data["nse_symbol"] == "SYNTHINFRA"
    assert company_data["isin"] == "IN0000000002"

    # Duplicate returns 409 Conflict.
    dup_resp = api_client.post(
        "/api/v1/companies",
        json={"name": "Duplicate Co", "nse_symbol": "SYNTHINFRA"},
    )
    assert dup_resp.status_code == 409

    # List & retrieve.
    list_resp = api_client.get("/api/v1/companies?limit=10&offset=0")
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1

    get_resp = api_client.get(f"/api/v1/companies/{company_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == company_id

    missing_resp = api_client.get(f"/api/v1/companies/{uuid.uuid4()}")
    assert missing_resp.status_code == 404

    # Ingest statement & metric via service for API retrieval tests.
    service = IngestionService(db_session)
    stmt_res = service.ingest_statement(
        NormalizedStatementInput(
            company_id=uuid.UUID(company_id),
            statement_type=StatementType.INCOME_STATEMENT,
            reporting_basis=ReportingBasis.CONSOLIDATED,
            fiscal_year=2025,
            period_start=date(2024, 4, 1),
            period_end=date(2025, 3, 31),
            currency="INR",
            unit_scale=UnitScale.INR_CRORE,
            line_items={"revenue": Decimal("500.00"), "ebitda": None},
            provenance=_synthetic_provenance(doc_id="API-SYNTH-STMT"),
        )
    )
    service.ingest_metric(
        NormalizedMetricInput(
            company_id=uuid.UUID(company_id),
            statement_id=stmt_res.record_id,
            metric_key="synthetic_revenue",
            metric_value=Decimal("500.000000"),
            fiscal_year=2025,
            period_start=date(2024, 4, 1),
            period_end=date(2025, 3, 31),
            reporting_basis=ReportingBasis.CONSOLIDATED,
            unit_scale=UnitScale.INR_CRORE,
            provenance=_synthetic_provenance(doc_id="API-SYNTH-METRIC"),
        )
    )
    db_session.commit()

    stmts_resp = api_client.get(
        f"/api/v1/companies/{company_id}/statements?reporting_basis=consolidated"
    )
    assert stmts_resp.status_code == 200
    stmts_body = stmts_resp.json()
    assert stmts_body["total"] == 1
    assert stmts_body["items"][0]["line_items"]["ebitda"] is None
    assert stmts_body["items"][0]["source"]["licensing_status"] == "synthetic_only"

    standalone_resp = api_client.get(
        f"/api/v1/companies/{company_id}/statements?reporting_basis=standalone"
    )
    assert standalone_resp.status_code == 200
    assert standalone_resp.json()["total"] == 0

    metrics_resp = api_client.get(
        f"/api/v1/companies/{company_id}/metrics?metric_key=synthetic_revenue"
    )
    assert metrics_resp.status_code == 200
    metrics_body = metrics_resp.json()
    assert metrics_body["total"] == 1
    assert metrics_body["items"][0]["metric_value"] == "500.000000"
    assert metrics_body["items"][0]["source"]["provider_name"] == "synthetic_fixture_provider"

    # Relationship check: DataSource -> statements & metrics.
    src = db_session.get(DataSource, stmt_res.source_id)
    assert src is not None
    assert len(src.statements) == 1


def test_db_enforces_single_latest_statement_and_metric(db_session: Session) -> None:
    """Partial unique index must reject two concurrent is_latest=True rows."""
    company = _create_synthetic_company(db_session)
    service = IngestionService(db_session)
    src1 = service.create_source(_synthetic_provenance(doc_id="RACE-STMT-1", revision=1))
    src2 = service.create_source(_synthetic_provenance(doc_id="RACE-STMT-2", revision=2))
    db_session.commit()

    db_session.add(
        FinancialStatement(
            company_id=company.id,
            source_id=src1.id,
            statement_type=StatementType.INCOME_STATEMENT,
            reporting_basis=ReportingBasis.CONSOLIDATED,
            fiscal_year=2025,
            period_start=date(2024, 4, 1),
            period_end=date(2025, 3, 31),
            currency="INR",
            unit_scale=UnitScale.INR_CRORE,
            revision_number=1,
            is_latest=True,
            line_items={"revenue": "100.00"},
        )
    )
    db_session.commit()

    # Different revision_number, still is_latest=True -> must violate partial unique index.
    db_session.add(
        FinancialStatement(
            company_id=company.id,
            source_id=src2.id,
            statement_type=StatementType.INCOME_STATEMENT,
            reporting_basis=ReportingBasis.CONSOLIDATED,
            fiscal_year=2025,
            period_start=date(2024, 4, 1),
            period_end=date(2025, 3, 31),
            currency="INR",
            unit_scale=UnitScale.INR_CRORE,
            revision_number=2,
            is_latest=True,
            line_items={"revenue": "105.00"},
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    db_session.add(
        FinancialMetric(
            company_id=company.id,
            source_id=src1.id,
            metric_key="synthetic_latest_guard",
            metric_value=Decimal("10.000000"),
            fiscal_year=2025,
            period_start=date(2024, 4, 1),
            period_end=date(2025, 3, 31),
            reporting_basis=ReportingBasis.STANDALONE,
            unit_scale=UnitScale.INR_CRORE,
            revision_number=1,
            is_latest=True,
        )
    )
    db_session.commit()

    db_session.add(
        FinancialMetric(
            company_id=company.id,
            source_id=src2.id,
            metric_key="synthetic_latest_guard",
            metric_value=Decimal("11.000000"),
            fiscal_year=2025,
            period_start=date(2024, 4, 1),
            period_end=date(2025, 3, 31),
            reporting_basis=ReportingBasis.STANDALONE,
            unit_scale=UnitScale.INR_CRORE,
            revision_number=2,
            is_latest=True,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_metric_rejects_mismatched_company_or_basis_statement_link(db_session: Session) -> None:
    company_a = _create_synthetic_company(db_session)
    company_b = Company(
        name="Other Synthetic Co Ltd",
        nse_symbol="OTHERSYN",
        sector="Industrials",
    )
    db_session.add(company_b)
    db_session.commit()
    db_session.refresh(company_b)

    service = IngestionService(db_session)
    sa_stmt = service.ingest_statement(
        NormalizedStatementInput(
            company_id=company_a.id,
            statement_type=StatementType.INCOME_STATEMENT,
            reporting_basis=ReportingBasis.STANDALONE,
            fiscal_year=2025,
            period_start=date(2024, 4, 1),
            period_end=date(2025, 3, 31),
            currency="INR",
            unit_scale=UnitScale.INR_CRORE,
            line_items={"revenue": Decimal("50.00")},
            provenance=_synthetic_provenance(doc_id="LINK-TEST-STMT"),
        )
    )
    db_session.commit()

    # Cross-company link must fail.
    with pytest.raises(DataValidationError, match="different company"):
        service.ingest_metric(
            NormalizedMetricInput(
                company_id=company_b.id,
                statement_id=sa_stmt.record_id,
                metric_key="synthetic_rev",
                metric_value=Decimal("50.00"),
                fiscal_year=2025,
                period_start=date(2024, 4, 1),
                period_end=date(2025, 3, 31),
                reporting_basis=ReportingBasis.STANDALONE,
                unit_scale=UnitScale.INR_CRORE,
                provenance=_synthetic_provenance(doc_id="LINK-TEST-M1"),
            )
        )

    # Cross-basis link (consolidated metric referencing standalone statement) must fail.
    with pytest.raises(DataValidationError, match="different reporting_basis"):
        service.ingest_metric(
            NormalizedMetricInput(
                company_id=company_a.id,
                statement_id=sa_stmt.record_id,
                metric_key="synthetic_rev",
                metric_value=Decimal("50.00"),
                fiscal_year=2025,
                period_start=date(2024, 4, 1),
                period_end=date(2025, 3, 31),
                reporting_basis=ReportingBasis.CONSOLIDATED,
                unit_scale=UnitScale.INR_CRORE,
                provenance=_synthetic_provenance(doc_id="LINK-TEST-M2"),
            )
        )
