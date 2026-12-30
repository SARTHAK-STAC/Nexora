"""Comprehensive synthetic tests for the financial data quality & validation framework.

All test inputs are explicitly synthetic fixtures — never real company or market data.
"""

import uuid
from collections.abc import Generator
from datetime import UTC, date, datetime
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.base import Base
from app.db.session import get_db
from app.financial.schemas import StatementSnapshot
from app.ingestion.schemas import NormalizedStatementInput, ProvenanceInput
from app.ingestion.service import IngestionService
from app.main import create_app
from app.models import Company
from app.models.enums import (
    LicensingStatus,
    ReportingBasis,
    SourceType,
    StatementType,
    UnitScale,
    VerificationStatus,
)
from app.quality.schemas import (
    RULE_VERSION,
    SourceMetadata,
    ValidationStatus,
    ValidationTolerances,
)
from app.quality.validator import FinancialDataQualityValidator


def _snap(
    *,
    company_id: uuid.UUID,
    statement_type: StatementType,
    line_items: dict[str, object],
    source_id: uuid.UUID | None = None,
    fiscal_year: int = 2025,
    fiscal_quarter: int | None = None,
    period_start: date = date(2024, 4, 1),
    period_end: date = date(2025, 3, 31),
    reporting_basis: ReportingBasis = ReportingBasis.CONSOLIDATED,
    currency: str = "INR",
    unit_scale: UnitScale = UnitScale.INR_CRORE,
) -> StatementSnapshot:
    return StatementSnapshot(
        id=uuid.uuid4(),
        company_id=company_id,
        source_id=source_id or uuid.uuid4(),
        statement_type=statement_type,
        reporting_basis=reporting_basis,
        fiscal_year=fiscal_year,
        fiscal_quarter=fiscal_quarter,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
        unit_scale=unit_scale,
        revision_number=1,
        is_latest=True,
        line_items=line_items,
    )


def _complete_source(source_id: uuid.UUID) -> dict[uuid.UUID, SourceMetadata]:
    return {
        source_id: SourceMetadata(
            source_id=source_id,
            provider_name="synthetic_dq_fixture",
            source_url="https://example.invalid/synthetic-dq",
            document_reference="SYNTH-DQ-REF",
            verification_status=VerificationStatus.VERIFIED,
            licensing_status=LicensingStatus.SYNTHETIC_ONLY,
        )
    }


def _check_map(report) -> dict[str, list]:  # type: ignore[no-untyped-def]
    result: dict[str, list] = {}
    for c in report.checks:
        result.setdefault(c.check_id, []).append(c)
    return result


def test_balanced_and_unbalanced_balance_sheet_with_tolerance() -> None:
    company_id = uuid.uuid4()
    src_id = uuid.uuid4()

    # Rounding difference of 0.50 passes default absolute tolerance of 1.00.
    balanced = _snap(
        company_id=company_id,
        source_id=src_id,
        statement_type=StatementType.BALANCE_SHEET,
        line_items={
            "total_assets": "100.50",
            "total_liabilities": "60.00",
            "total_equity": "40.00",
        },
    )
    report_ok = FinancialDataQualityValidator().validate(
        company_id=company_id,
        reporting_basis=ReportingBasis.CONSOLIDATED,
        statements=[balanced],
        sources_by_id=_complete_source(src_id),
    )
    assert report_ok.overall_status == ValidationStatus.PASS
    assert report_ok.rule_version == RULE_VERSION
    assert _check_map(report_ok)["BS_ACCOUNTING_IDENTITY"][0].status == ValidationStatus.PASS

    # Strict tolerance fails the same 0.50 difference.
    report_fail = FinancialDataQualityValidator().validate(
        company_id=company_id,
        reporting_basis=ReportingBasis.CONSOLIDATED,
        statements=[balanced],
        sources_by_id=_complete_source(src_id),
        tolerances=ValidationTolerances(
            absolute_tolerance=Decimal("0.10"),
            relative_tolerance_pct=Decimal("0.00"),
        ),
    )
    assert report_fail.overall_status == ValidationStatus.FAIL
    assert _check_map(report_fail)["BS_ACCOUNTING_IDENTITY"][0].status == ValidationStatus.FAIL


def test_negative_equity_warns_without_failing_while_negative_assets_fails() -> None:
    company_id = uuid.uuid4()
    src_id = uuid.uuid4()

    legit_neg_eq = _snap(
        company_id=company_id,
        source_id=src_id,
        statement_type=StatementType.BALANCE_SHEET,
        line_items={"total_assets": "100", "total_liabilities": "120", "total_equity": "-20"},
    )
    rep_eq = FinancialDataQualityValidator().validate(
        company_id=company_id,
        reporting_basis=ReportingBasis.CONSOLIDATED,
        statements=[legit_neg_eq],
        sources_by_id=_complete_source(src_id),
    )
    assert rep_eq.overall_status == ValidationStatus.WARNING
    assert _check_map(rep_eq)["BS_ACCOUNTING_IDENTITY"][0].status == ValidationStatus.PASS
    assert _check_map(rep_eq)["BS_NEGATIVE_EQUITY"][0].status == ValidationStatus.WARNING

    bad_assets = _snap(
        company_id=company_id,
        source_id=src_id,
        statement_type=StatementType.BALANCE_SHEET,
        line_items={"total_assets": "-50", "total_liabilities": "10", "total_equity": "-60"},
    )
    rep_assets = FinancialDataQualityValidator().validate(
        company_id=company_id,
        reporting_basis=ReportingBasis.CONSOLIDATED,
        statements=[bad_assets],
        sources_by_id=_complete_source(src_id),
    )
    assert rep_assets.overall_status == ValidationStatus.FAIL
    assert _check_map(rep_assets)["BS_NEGATIVE_ASSETS"][0].status == ValidationStatus.FAIL


def test_income_statement_and_cash_flow_reconciliations() -> None:
    company_id = uuid.uuid4()
    src_id = uuid.uuid4()

    inc = _snap(
        company_id=company_id,
        source_id=src_id,
        statement_type=StatementType.INCOME_STATEMENT,
        line_items={
            "revenue": "100",
            "cost_of_goods_sold": "60",
            "gross_profit": "40",
            "operating_profit": "25",
            "net_profit": "120",  # > revenue -> warning
        },
    )
    cf = _snap(
        company_id=company_id,
        source_id=src_id,
        statement_type=StatementType.CASH_FLOW,
        line_items={
            "operating_cash_flow": "50",
            "investing_cash_flow": "-20",
            "financing_cash_flow": "-10",
            "net_change_in_cash": "5",  # expected 20 -> FAIL
            "capital_expenditure": "15",  # positive -> sign convention WARNING
        },
    )

    rep = FinancialDataQualityValidator().validate(
        company_id=company_id,
        reporting_basis=ReportingBasis.CONSOLIDATED,
        statements=[inc, cf],
        sources_by_id=_complete_source(src_id),
    )
    checks = _check_map(rep)
    assert checks["IS_GROSS_PROFIT_RECONCILIATION"][0].status == ValidationStatus.PASS
    assert checks["IS_PROFIT_EXCEEDS_REVENUE"][0].status == ValidationStatus.WARNING
    assert checks["CF_RECONCILIATION"][0].status == ValidationStatus.FAIL
    assert "OCF+ICF+CFF" in checks["CF_RECONCILIATION"][0].message
    assert checks["CF_CAPEX_SIGN_CONVENTION"][0].status == ValidationStatus.WARNING

    # Free Cash Flow ('free_cash_flow' / 'fcf') MUST NOT be confused with financing cash flow.
    cf_with_free_cf_only = _snap(
        company_id=company_id,
        source_id=src_id,
        statement_type=StatementType.CASH_FLOW,
        line_items={
            "operating_cash_flow": "50",
            "investing_cash_flow": "-20",
            "free_cash_flow": "35",
            "fcf": "35",
            "net_change_in_cash": "65",
        },
    )
    rep_fcf = FinancialDataQualityValidator().validate(
        company_id=company_id,
        reporting_basis=ReportingBasis.CONSOLIDATED,
        statements=[cf_with_free_cf_only],
        sources_by_id=_complete_source(src_id),
    )
    cf_check = _check_map(rep_fcf)["CF_RECONCILIATION"][0]
    assert cf_check.status == ValidationStatus.WARNING
    assert "financing_cash_flow" in cf_check.line_items


def test_cross_statement_net_income_cash_balance_and_currency_mismatch() -> None:
    company_id = uuid.uuid4()
    src_id = uuid.uuid4()

    open_bs = _snap(
        company_id=company_id,
        source_id=src_id,
        statement_type=StatementType.BALANCE_SHEET,
        fiscal_year=2024,
        period_start=date(2023, 4, 1),
        period_end=date(2024, 3, 31),
        line_items={
            "total_assets": "100",
            "total_liabilities": "40",
            "total_equity": "60",
            "cash_and_equivalents": "10",
        },
    )
    close_bs = _snap(
        company_id=company_id,
        source_id=src_id,
        statement_type=StatementType.BALANCE_SHEET,
        fiscal_year=2025,
        period_start=date(2024, 4, 1),
        period_end=date(2025, 3, 31),
        line_items={
            "total_assets": "120",
            "total_liabilities": "40",
            "total_equity": "80",
            "cash_and_equivalents": "30",  # 10 + 20 = 30
        },
    )
    inc = _snap(
        company_id=company_id,
        source_id=src_id,
        statement_type=StatementType.INCOME_STATEMENT,
        unit_scale=UnitScale.INR_LAKH,  # 2000 lakh = 20 crore
        line_items={"revenue": "10000", "operating_profit": "3000", "net_profit": "2000"},
    )
    cf = _snap(
        company_id=company_id,
        source_id=src_id,
        statement_type=StatementType.CASH_FLOW,
        unit_scale=UnitScale.INR_CRORE,
        line_items={
            "net_profit": "20",
            "operating_cash_flow": "30",
            "investing_cash_flow": "-5",
            "financing_cash_flow": "-5",
            "net_change_in_cash": "20",
        },
    )

    rep = FinancialDataQualityValidator().validate(
        company_id=company_id,
        reporting_basis=ReportingBasis.CONSOLIDATED,
        statements=[open_bs, close_bs, inc, cf],
        sources_by_id=_complete_source(src_id),
    )
    checks = _check_map(rep)
    assert checks["XS_UNIT_SCALE_CONSISTENCY"][0].status == ValidationStatus.WARNING
    assert checks["XS_NET_INCOME_MATCH"][0].status == ValidationStatus.PASS
    assert checks["XS_CASH_BALANCE_RECONCILIATION"][0].status == ValidationStatus.PASS

    # Currency mismatch must FAIL.
    usd_cf = cf.model_copy(update={"currency": "USD"})
    rep_curr = FinancialDataQualityValidator().validate(
        company_id=company_id,
        reporting_basis=ReportingBasis.CONSOLIDATED,
        statements=[inc, usd_cf],
        sources_by_id=_complete_source(src_id),
    )
    assert _check_map(rep_curr)["XS_CURRENCY_CONSISTENCY"][0].status == ValidationStatus.FAIL


def test_duplicate_keys_non_finite_values_and_missing_provenance() -> None:
    company_id = uuid.uuid4()
    bad_stmt = _snap(
        company_id=company_id,
        statement_type=StatementType.INCOME_STATEMENT,
        currency="XYZ",
        fiscal_quarter=3,
        period_start=date(2024, 4, 1),
        period_end=date(2024, 12, 31),  # cumulative 275 days
        line_items={"Revenue": "100", " revenue ": "120", "ebit": "NaN", "net_profit": 10.5},
    )
    rep = FinancialDataQualityValidator().validate(
        company_id=company_id,
        reporting_basis=ReportingBasis.CONSOLIDATED,
        statements=[bad_stmt],
        sources_by_id=None,
    )
    checks = _check_map(rep)
    assert rep.overall_status == ValidationStatus.FAIL
    assert checks["GEN_DUPLICATE_LINE_ITEMS"][0].status == ValidationStatus.FAIL
    assert checks["GEN_QUARTER_DURATION"][0].status == ValidationStatus.WARNING
    assert checks["GEN_CURRENCY_SUPPORTED"][0].status == ValidationStatus.FAIL
    assert checks["GEN_NON_FINITE_VALUES"][0].status == ValidationStatus.FAIL
    assert checks["GEN_PROVENANCE_COMPLETE"][0].status == ValidationStatus.WARNING


def test_quality_api_endpoint_returns_report_and_respects_basis() -> None:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    db = factory()

    company = Company(name="Synthetic Quality Co", nse_symbol="SYNTHDQ")
    db.add(company)
    db.commit()
    db.refresh(company)

    svc = IngestionService(db)
    svc.ingest_statement(
        NormalizedStatementInput(
            company_id=company.id,
            statement_type=StatementType.BALANCE_SHEET,
            reporting_basis=ReportingBasis.STANDALONE,
            fiscal_year=2025,
            period_start=date(2024, 4, 1),
            period_end=date(2025, 3, 31),
            currency="INR",
            unit_scale=UnitScale.INR_CRORE,
            line_items={
                "total_assets": Decimal("100"),
                "total_liabilities": Decimal("40"),
                "total_equity": Decimal("60"),
            },
            provenance=ProvenanceInput(
                provider_name="synthetic_dq_api",
                source_type=SourceType.SYNTHETIC_TEST_FIXTURE,
                source_url="https://example.invalid/dq-api",
                original_document_id="SYNTH-DQ-API-1",
                retrieved_at=datetime(2026, 12, 30, 10, 0, tzinfo=UTC),
                verification_status=VerificationStatus.VERIFIED,
                licensing_status=LicensingStatus.SYNTHETIC_ONLY,
            ),
        )
    )
    db.commit()

    app = create_app(
        Settings(
            _env_file=None,
            APP_ENV="test",
            DATABASE_URL="postgresql+psycopg://nexora:test@localhost:5432/nexora_test",
        )
    )

    def override_get_db() -> Generator[Session, None, None]:
        yield db

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            missing = client.get(
                f"/api/v1/companies/{uuid.uuid4()}/quality?reporting_basis=standalone"
            )
            assert missing.status_code == 404

            resp = client.get(f"/api/v1/companies/{company.id}/quality?reporting_basis=standalone")
            assert resp.status_code == 200
            body = resp.json()
            assert body["overall_status"] == "pass"
            assert body["rule_version"] == RULE_VERSION
            assert body["summary"]["failed"] == 0
    finally:
        db.close()
        Base.metadata.drop_all(engine)
        engine.dispose()
