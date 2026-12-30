"""Comprehensive unit and API tests for the deterministic financial calculation engine.

All inputs are explicitly synthetic test fixtures — never real company or market data.
"""

import uuid
from collections.abc import Generator
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.base import Base
from app.db.session import get_db
from app.financial.calculator import FinancialCalculator, _is_discrete_quarter
from app.financial.exceptions import BasisMismatchError, UnitScaleError
from app.financial.formulas import (
    compute_debt_to_equity,
    compute_free_cash_flow,
    compute_growth_pct,
    compute_margin_pct,
    compute_ocf_to_net_profit,
    compute_return_on_average_balance_pct,
)
from app.financial.line_items import normalize_unit_scale, resolve_line_item
from app.financial.schemas import (
    FORMULA_VERSION,
    CalculationStatus,
    StatementSnapshot,
    UnavailableReason,
)
from app.ingestion.schemas import NormalizedStatementInput, ProvenanceInput
from app.ingestion.service import IngestionService
from app.main import create_app
from app.models import Company, FinancialMetric
from app.models.enums import (
    DataQualityStatus,
    LicensingStatus,
    ReportingBasis,
    SourceType,
    StatementType,
    UnitScale,
    VerificationStatus,
)


def _snap(
    *,
    company_id: uuid.UUID,
    statement_type: StatementType,
    fiscal_year: int,
    period_start: date,
    period_end: date,
    line_items: dict[str, object],
    fiscal_quarter: int | None = None,
    reporting_basis: ReportingBasis = ReportingBasis.CONSOLIDATED,
    currency: str = "INR",
    unit_scale: UnitScale = UnitScale.INR_CRORE,
    revision_number: int = 1,
    is_latest: bool = True,
) -> StatementSnapshot:
    return StatementSnapshot(
        id=uuid.uuid4(),
        company_id=company_id,
        source_id=uuid.uuid4(),
        statement_type=statement_type,
        reporting_basis=reporting_basis,
        fiscal_year=fiscal_year,
        fiscal_quarter=fiscal_quarter,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
        unit_scale=unit_scale,
        revision_number=revision_number,
        is_latest=is_latest,
        line_items=line_items,
    )


def _synthetic_provenance(doc_id: str, revision: int = 1) -> ProvenanceInput:
    return ProvenanceInput(
        provider_name="synthetic_engine_fixture",
        source_type=SourceType.SYNTHETIC_TEST_FIXTURE,
        source_url="https://example.invalid/synthetic-engine",
        original_document_id=doc_id,
        retrieved_at=datetime(2026, 12, 30, 9, 0, tzinfo=UTC),
        data_revision=revision,
        verification_status=VerificationStatus.UNVERIFIED,
        licensing_status=LicensingStatus.SYNTHETIC_ONLY,
    )


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    session = factory()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_decimal_precision_and_float_rejection() -> None:
    # Exact repeating decimal rounds cleanly with ROUND_HALF_UP to 6 decimal places.
    val, reason, _ = compute_margin_pct(Decimal("1"), Decimal("3"))
    assert reason is None
    assert val == Decimal("33.333333")

    # Binary floats are explicitly rejected to prevent silent precision loss.
    with pytest.raises(TypeError, match="Binary float"):
        resolve_line_item({"revenue": 100.1}, "revenue")

    # Missing keys and explicit None never coerce to 0.
    missing_val, missing_alias = resolve_line_item({"revenue": None}, "revenue")
    assert missing_val is None
    assert missing_alias == "revenue"
    absent_val, absent_alias = resolve_line_item({}, "revenue")
    assert absent_val is None
    assert absent_alias is None


def test_unit_scale_normalization() -> None:
    # 100 INR Lakh == 1 INR Crore exactly.
    assert normalize_unit_scale(
        Decimal("100"), UnitScale.INR_LAKH, UnitScale.INR_CRORE, "INR"
    ) == Decimal("1")
    # 2 INR Crore == 20000000 INR Actual.
    assert normalize_unit_scale(
        Decimal("2"), UnitScale.INR_CRORE, UnitScale.INR_ACTUAL, "INR"
    ) == Decimal("20000000")
    with pytest.raises(UnitScaleError):
        normalize_unit_scale(Decimal("1"), UnitScale.INR_CRORE, UnitScale.USD_MILLION, "INR")


def test_formula_edge_cases_zero_negative_and_sign_changes() -> None:
    # Growth sign changes and zero denominators
    assert compute_growth_pct(Decimal("100"), Decimal("0"))[1] == UnavailableReason.ZERO_DENOMINATOR
    assert compute_growth_pct(Decimal("50"), Decimal("-10"))[1] == UnavailableReason.SIGN_CHANGE
    assert compute_growth_pct(Decimal("-5"), Decimal("20"))[1] == UnavailableReason.SIGN_CHANGE
    assert compute_growth_pct(Decimal("125"), Decimal("100"))[0] == Decimal("25.000000")

    # Margins
    assert compute_margin_pct(Decimal("10"), Decimal("0"))[1] == UnavailableReason.ZERO_DENOMINATOR
    assert (
        compute_margin_pct(Decimal("10"), Decimal("-100"))[1]
        == UnavailableReason.NEGATIVE_DENOMINATOR
    )

    # Return on average balance
    assert (
        compute_return_on_average_balance_pct(Decimal("20"), None, Decimal("100"), label="equity")[
            1
        ]
        == UnavailableReason.MISSING_OPENING_BALANCE
    )
    assert (
        compute_return_on_average_balance_pct(
            Decimal("20"), Decimal("-100"), Decimal("50"), label="equity"
        )[1]
        == UnavailableReason.NEGATIVE_DENOMINATOR
    )

    # Debt to equity
    assert (
        compute_debt_to_equity(Decimal("50"), Decimal("0"))[1] == UnavailableReason.ZERO_DENOMINATOR
    )
    assert (
        compute_debt_to_equity(Decimal("50"), Decimal("-10"))[1]
        == UnavailableReason.NEGATIVE_DENOMINATOR
    )

    # Free cash flow handles both positive and negative CapEx reporting conventions.
    assert compute_free_cash_flow(Decimal("100"), Decimal("30"))[0] == Decimal("70.000000")
    assert compute_free_cash_flow(Decimal("100"), Decimal("-30"))[0] == Decimal("70.000000")
    assert compute_free_cash_flow(Decimal("100"), None)[1] == UnavailableReason.MISSING_INPUT

    # OCF / Net profit
    assert (
        compute_ocf_to_net_profit(Decimal("90"), Decimal("0"))[1]
        == UnavailableReason.ZERO_DENOMINATOR
    )
    neg_ratio, neg_reason, _, neg_warnings = compute_ocf_to_net_profit(
        Decimal("90"), Decimal("-30")
    )
    assert neg_reason is None
    assert neg_ratio == Decimal("-3.000000")
    assert len(neg_warnings) == 1
    assert "Negative net profit" in neg_warnings[0]


def test_full_annual_calculation_with_unit_normalization_and_average_balances() -> None:
    company_id = uuid.uuid4()
    fy24_is = _snap(
        company_id=company_id,
        statement_type=StatementType.INCOME_STATEMENT,
        fiscal_year=2024,
        period_start=date(2023, 4, 1),
        period_end=date(2024, 3, 31),
        unit_scale=UnitScale.INR_LAKH,  # 10,000 lakh == 100 crore
        line_items={
            "revenue_from_operations": "10000",
            "cost_of_goods_sold": "6000",
            "ebit": "2000",
            "pat": "1000",
            "eps_diluted": "10",
        },
    )
    # Superseded FY25 revision must be ignored.
    fy25_is_stale = _snap(
        company_id=company_id,
        statement_type=StatementType.INCOME_STATEMENT,
        fiscal_year=2025,
        period_start=date(2024, 4, 1),
        period_end=date(2025, 3, 31),
        revision_number=1,
        is_latest=False,
        line_items={"revenue": "999999", "pat": "999999"},
    )
    fy25_is = _snap(
        company_id=company_id,
        statement_type=StatementType.INCOME_STATEMENT,
        fiscal_year=2025,
        period_start=date(2024, 4, 1),
        period_end=date(2025, 3, 31),
        revision_number=2,
        is_latest=True,
        line_items={
            "revenue_from_operations": "125",
            "cost_of_goods_sold": "75",
            "ebit": "30",
            "pat": "20",
            "eps_diluted": "12",
        },
    )
    fy24_bs = _snap(
        company_id=company_id,
        statement_type=StatementType.BALANCE_SHEET,
        fiscal_year=2024,
        period_start=date(2023, 4, 1),
        period_end=date(2024, 3, 31),
        line_items={
            "total_equity": "80",
            "total_debt": "40",
            "total_assets": "180",
            "current_liabilities": "30",  # CE = 150
        },
    )
    fy25_bs = _snap(
        company_id=company_id,
        statement_type=StatementType.BALANCE_SHEET,
        fiscal_year=2025,
        period_start=date(2024, 4, 1),
        period_end=date(2025, 3, 31),
        line_items={
            "total_equity": "120",  # Avg equity = 100 -> ROE = 20 / 100 = 20%
            "total_debt": "60",  # D/E = 60 / 120 = 0.5
            "total_assets": "200",
            "current_liabilities": "50",  # CE = 150, Avg CE = 150 -> ROCE = 30 / 150 = 20%
        },
    )
    fy25_cf = _snap(
        company_id=company_id,
        statement_type=StatementType.CASH_FLOW,
        fiscal_year=2025,
        period_start=date(2024, 4, 1),
        period_end=date(2025, 3, 31),
        line_items={
            "net_cash_from_operating_activities": "25",
            "capital_expenditure": "-10",
        },
    )

    batch = FinancialCalculator().calculate(
        company_id=company_id,
        reporting_basis=ReportingBasis.CONSOLIDATED,
        statements=[fy24_is, fy25_is_stale, fy25_is, fy24_bs, fy25_bs, fy25_cf],
        fiscal_year=2025,
    )
    calc = {m.metric_key: m.value for m in batch.calculated}
    assert batch.formula_version == FORMULA_VERSION
    assert calc["revenue_growth_yoy"] == Decimal("25.000000")
    assert calc["net_profit_growth_yoy"] == Decimal("100.000000")
    assert calc["eps_growth_yoy"] == Decimal("20.000000")
    assert calc["gross_profit_margin"] == Decimal("40.000000")
    assert calc["operating_profit_margin"] == Decimal("24.000000")
    assert calc["net_profit_margin"] == Decimal("16.000000")
    assert calc["roe"] == Decimal("20.000000")
    assert calc["roce"] == Decimal("20.000000")
    assert calc["debt_to_equity"] == Decimal("0.500000")
    assert calc["operating_cash_flow"] == Decimal("25.000000")
    assert calc["free_cash_flow"] == Decimal("15.000000")
    assert calc["ocf_to_net_profit"] == Decimal("1.250000")


def test_quarterly_qoq_yoy_and_annual_separation() -> None:
    company_id = uuid.uuid4()
    fy24_annual = _snap(
        company_id=company_id,
        statement_type=StatementType.INCOME_STATEMENT,
        fiscal_year=2024,
        fiscal_quarter=None,
        period_start=date(2023, 4, 1),
        period_end=date(2024, 3, 31),
        line_items={"revenue": "400"},
    )
    fy24_q4 = _snap(
        company_id=company_id,
        statement_type=StatementType.INCOME_STATEMENT,
        fiscal_year=2024,
        fiscal_quarter=4,
        period_start=date(2024, 1, 1),
        period_end=date(2024, 3, 31),
        line_items={"revenue": "100"},
    )
    fy25_q1 = _snap(
        company_id=company_id,
        statement_type=StatementType.INCOME_STATEMENT,
        fiscal_year=2025,
        fiscal_quarter=1,
        period_start=date(2024, 4, 1),
        period_end=date(2024, 6, 30),
        line_items={"revenue": "110"},
    )

    batch = FinancialCalculator().calculate(
        company_id=company_id,
        reporting_basis=ReportingBasis.CONSOLIDATED,
        statements=[fy24_annual, fy24_q4, fy25_q1],
        fiscal_year=2025,
        fiscal_quarter=1,
    )
    calc = {m.metric_key: m for m in batch.calculated}
    unavail = {m.metric_key: m for m in batch.unavailable}

    # Q1 FY25 QoQ compares to Q4 FY24 (110 vs 100 = +10%).
    assert calc["revenue_growth_qoq"].value == Decimal("10.000000")
    # Q1 FY25 YoY MUST NOT compare against FY24 annual -> missing_prior_period.
    assert unavail["revenue_growth_yoy"].reason == UnavailableReason.MISSING_PRIOR_PERIOD
    # ROE & ROCE unavailable without opening/closing balance sheets.
    assert unavail["roe"].reason == UnavailableReason.MISSING_OPENING_BALANCE
    assert unavail["roce"].reason == UnavailableReason.MISSING_OPENING_BALANCE


def test_basis_mismatch_and_currency_mismatch() -> None:
    company_id = uuid.uuid4()
    standalone_stmt = _snap(
        company_id=company_id,
        statement_type=StatementType.INCOME_STATEMENT,
        fiscal_year=2025,
        period_start=date(2024, 4, 1),
        period_end=date(2025, 3, 31),
        reporting_basis=ReportingBasis.STANDALONE,
        line_items={"revenue": "100"},
    )
    with pytest.raises(BasisMismatchError):
        FinancialCalculator().calculate(
            company_id=company_id,
            reporting_basis=ReportingBasis.CONSOLIDATED,
            statements=[standalone_stmt],
        )

    inr_24 = _snap(
        company_id=company_id,
        statement_type=StatementType.INCOME_STATEMENT,
        fiscal_year=2024,
        period_start=date(2023, 4, 1),
        period_end=date(2024, 3, 31),
        currency="INR",
        unit_scale=UnitScale.INR_CRORE,
        line_items={"revenue": "100"},
    )
    usd_25 = _snap(
        company_id=company_id,
        statement_type=StatementType.INCOME_STATEMENT,
        fiscal_year=2025,
        period_start=date(2024, 4, 1),
        period_end=date(2025, 3, 31),
        currency="USD",
        unit_scale=UnitScale.USD_MILLION,
        line_items={"revenue": "15"},
    )
    batch = FinancialCalculator().calculate(
        company_id=company_id,
        reporting_basis=ReportingBasis.CONSOLIDATED,
        statements=[inr_24, usd_25],
        fiscal_year=2025,
    )
    unavail = {m.metric_key: m for m in batch.unavailable}
    assert unavail["revenue_growth_yoy"].reason == UnavailableReason.CURRENCY_MISMATCH


def test_calculate_endpoint_and_persistence(db_session: Session) -> None:
    company = Company(name="Synthetic Calc Co", nse_symbol="SYNTHCALC")
    db_session.add(company)
    db_session.commit()
    db_session.refresh(company)

    svc = IngestionService(db_session)
    svc.ingest_statement(
        NormalizedStatementInput(
            company_id=company.id,
            statement_type=StatementType.INCOME_STATEMENT,
            reporting_basis=ReportingBasis.CONSOLIDATED,
            fiscal_year=2025,
            period_start=date(2024, 4, 1),
            period_end=date(2025, 3, 31),
            currency="INR",
            unit_scale=UnitScale.INR_CRORE,
            line_items={"revenue": Decimal("200"), "ebit": Decimal("50"), "pat": Decimal("30")},
            provenance=_synthetic_provenance("CALC-API-IS-25"),
        )
    )
    svc.ingest_statement(
        NormalizedStatementInput(
            company_id=company.id,
            statement_type=StatementType.CASH_FLOW,
            reporting_basis=ReportingBasis.CONSOLIDATED,
            fiscal_year=2025,
            period_start=date(2024, 4, 1),
            period_end=date(2025, 3, 31),
            currency="INR",
            unit_scale=UnitScale.INR_CRORE,
            line_items={"operating_cash_flow": Decimal("45"), "capital_expenditure": None},
            provenance=_synthetic_provenance("CALC-API-CF-25"),
        )
    )
    db_session.commit()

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
        missing = client.post(
            f"/api/v1/companies/{uuid.uuid4()}/calculate",
            json={"reporting_basis": "consolidated"},
        )
        assert missing.status_code == 404

        resp = client.post(
            f"/api/v1/companies/{company.id}/calculate",
            json={"reporting_basis": "consolidated", "fiscal_year": 2025, "persist": True},
        )
        assert resp.status_code == 200
        body = resp.json()
        calc = {item["metric_key"]: item for item in body["calculated"]}
        unavail = {item["metric_key"]: item for item in body["unavailable"]}

        assert calc["operating_profit_margin"]["value"] == "25.000000"
        assert calc["net_profit_margin"]["value"] == "15.000000"
        assert calc["ocf_to_net_profit"]["value"] == "1.500000"
        assert calc["operating_profit_margin"]["status"] == CalculationStatus.CALCULATED.value
        assert unavail["free_cash_flow"]["reason"] == UnavailableReason.MISSING_INPUT.value
        assert unavail["roe"]["reason"] == UnavailableReason.MISSING_OPENING_BALANCE.value

    persisted = db_session.scalars(
        select(FinancialMetric).where(
            FinancialMetric.company_id == company.id,
            FinancialMetric.is_latest.is_(True),
        )
    ).all()
    assert len(persisted) == len(body["calculated"])
    for metric in persisted:
        assert metric.formula_version == FORMULA_VERSION
        assert metric.data_quality_status == DataQualityStatus.CALCULATED
        assert metric.source_id is not None
        assert "calculated_at" in (metric.input_references or {})


def test_audit_regressions_eps_cumulative_quarter_capex_and_provenance() -> None:
    company_id = uuid.uuid4()

    # 1. EPS is per-share and MUST NOT be scaled when monetary unit scales differ.
    fy24_is = _snap(
        company_id=company_id,
        statement_type=StatementType.INCOME_STATEMENT,
        fiscal_year=2024,
        period_start=date(2023, 4, 1),
        period_end=date(2024, 3, 31),
        unit_scale=UnitScale.INR_LAKH,
        line_items={"revenue": "10000", "eps_basic": "10", "ebit": "1000", "pat": "500"},
    )
    fy25_is = _snap(
        company_id=company_id,
        statement_type=StatementType.INCOME_STATEMENT,
        fiscal_year=2025,
        period_start=date(2024, 4, 1),
        period_end=date(2025, 3, 31),
        unit_scale=UnitScale.INR_CRORE,
        line_items={
            "revenue": "125",
            "eps_basic": "15",  # +50% YoY (must NOT be divided by 100!)
            "gross_profit": "60",
            "cost_of_goods_sold": "65",  # reported gross_profit must not double-subtract COGS
            "ebit": "20",
            "pat": "10",
        },
    )
    fy24_bs = _snap(
        company_id=company_id,
        statement_type=StatementType.BALANCE_SHEET,
        fiscal_year=2024,
        period_start=date(2023, 4, 1),
        period_end=date(2024, 3, 31),
        line_items={
            "total_equity": "80",
            "total_assets": "150",
            "current_liabilities": "50",
        },
    )
    fy25_bs = _snap(
        company_id=company_id,
        statement_type=StatementType.BALANCE_SHEET,
        fiscal_year=2025,
        period_start=date(2024, 4, 1),
        period_end=date(2025, 3, 31),
        line_items={
            "total_equity": "120",
            "total_assets": "250",
            "current_liabilities": "50",
        },
    )
    # 2. Generic investing cash flow MUST NOT be mapped to CapEx.
    fy25_cf = _snap(
        company_id=company_id,
        statement_type=StatementType.CASH_FLOW,
        fiscal_year=2025,
        period_start=date(2024, 4, 1),
        period_end=date(2025, 3, 31),
        line_items={
            "operating_cash_flow": "40",
            "cash_flow_from_investing_activities": "-100",
        },
    )

    batch = FinancialCalculator().calculate(
        company_id=company_id,
        reporting_basis=ReportingBasis.CONSOLIDATED,
        statements=[fy24_is, fy25_is, fy24_bs, fy25_bs, fy25_cf],
        fiscal_year=2025,
    )
    calc = {m.metric_key: m for m in batch.calculated}
    unavail = {m.metric_key: m for m in batch.unavailable}

    assert calc["eps_growth_yoy"].value == Decimal("50.000000")
    assert calc["gross_profit_margin"].value == Decimal("48.000000")  # 60 / 125 = 48%
    assert unavail["free_cash_flow"].reason == UnavailableReason.MISSING_INPUT

    # 3. ROE/ROCE provenance explicitly tracks opening & closing balance sheets + source_ids.
    for metric_key in ("roe", "roce"):
        refs = calc[metric_key].input_references
        assert refs["income_statement_id"] == str(fy25_is.id)
        assert refs["opening_balance_sheet_id"] == str(fy24_bs.id)
        assert refs["closing_balance_sheet_id"] == str(fy25_bs.id)
        assert str(fy25_is.source_id) in refs["source_ids"]
        assert str(fy24_bs.source_id) in refs["source_ids"]
        assert str(fy25_bs.source_id) in refs["source_ids"]

    # 3b. Verify _is_discrete_quarter accepts all standard/leap-year quarters and rejects YTD.
    for fq, p_start, p_end in [
        (1, date(2024, 4, 1), date(2024, 6, 30)),  # 91 days
        (2, date(2024, 7, 1), date(2024, 9, 30)),  # 92 days
        (3, date(2024, 10, 1), date(2024, 12, 31)),  # 92 days
        (4, date(2024, 1, 1), date(2024, 3, 31)),  # 91 days (leap year)
        (4, date(2025, 1, 1), date(2025, 3, 31)),  # 90 days (non-leap year)
    ]:
        q_stmt = _snap(
            company_id=company_id,
            statement_type=StatementType.INCOME_STATEMENT,
            fiscal_year=2025,
            fiscal_quarter=fq,
            period_start=p_start,
            period_end=p_end,
            line_items={"revenue": "100"},
        )
        assert _is_discrete_quarter(q_stmt) is True

    for fq, p_start, p_end in [
        (2, date(2024, 4, 1), date(2024, 9, 30)),  # 6M YTD (183 days)
        (3, date(2024, 4, 1), date(2024, 12, 31)),  # 9M YTD (275 days)
        (4, date(2024, 4, 1), date(2025, 3, 31)),  # Full year (365 days)
    ]:
        ytd_stmt = _snap(
            company_id=company_id,
            statement_type=StatementType.INCOME_STATEMENT,
            fiscal_year=2025,
            fiscal_quarter=fq,
            period_start=p_start,
            period_end=p_end,
            line_items={"revenue": "300"},
        )
        assert _is_discrete_quarter(ytd_stmt) is False

    # 4. Cumulative 9M YTD statement tagged fiscal_quarter=3 MUST NOT compare as discrete quarter.
    ytd_9m = _snap(
        company_id=company_id,
        statement_type=StatementType.INCOME_STATEMENT,
        fiscal_year=2025,
        fiscal_quarter=3,
        period_start=date(2024, 4, 1),
        period_end=date(2024, 12, 31),  # 275 days (cumulative)
        line_items={"revenue": "300"},
    )
    discrete_q3_prev = _snap(
        company_id=company_id,
        statement_type=StatementType.INCOME_STATEMENT,
        fiscal_year=2024,
        fiscal_quarter=3,
        period_start=date(2023, 10, 1),
        period_end=date(2023, 12, 31),  # 92 days (discrete)
        line_items={"revenue": "90"},
    )
    q_batch = FinancialCalculator().calculate(
        company_id=company_id,
        reporting_basis=ReportingBasis.CONSOLIDATED,
        statements=[discrete_q3_prev, ytd_9m],
        fiscal_year=2025,
        fiscal_quarter=3,
    )
    q_unavail = {m.metric_key: m for m in q_batch.unavailable}
    assert q_unavail["revenue_growth_yoy"].reason == UnavailableReason.PERIOD_MISMATCH


def test_recalculation_after_source_revision_supersedes_stale_metric(db_session: Session) -> None:
    company = Company(name="Synthetic Revision Co", nse_symbol="SYNTHREV")
    db_session.add(company)
    db_session.commit()
    db_session.refresh(company)

    svc = IngestionService(db_session)
    svc.ingest_statement(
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
            line_items={
                "operating_cash_flow": Decimal("100"),
                "capital_expenditure": Decimal("25"),
            },
            provenance=_synthetic_provenance("REV-CF-V1", revision=1),
        )
    )
    db_session.commit()

    from app.financial.persistence import calculate_company_metrics

    calculate_company_metrics(
        db_session,
        company_id=company.id,
        reporting_basis=ReportingBasis.CONSOLIDATED,
        fiscal_year=2025,
        persist=True,
    )

    fcf_v1 = db_session.scalar(
        select(FinancialMetric).where(
            FinancialMetric.company_id == company.id,
            FinancialMetric.metric_key == "free_cash_flow",
            FinancialMetric.is_latest.is_(True),
        )
    )
    assert fcf_v1 is not None and fcf_v1.metric_value == Decimal("75.000000")

    # Revise source CF statement so CapEx is now missing (None).
    svc.ingest_statement(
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
            line_items={"operating_cash_flow": Decimal("100"), "capital_expenditure": None},
            provenance=_synthetic_provenance("REV-CF-V2", revision=2),
        )
    )
    db_session.commit()

    calculate_company_metrics(
        db_session,
        company_id=company.id,
        reporting_basis=ReportingBasis.CONSOLIDATED,
        fiscal_year=2025,
        persist=True,
    )

    all_fcf = db_session.scalars(
        select(FinancialMetric)
        .where(
            FinancialMetric.company_id == company.id,
            FinancialMetric.metric_key == "free_cash_flow",
        )
        .order_by(FinancialMetric.revision_number.asc())
    ).all()
    assert len(all_fcf) == 2
    assert all_fcf[0].is_latest is False
    assert all_fcf[0].metric_value == Decimal("75.000000")  # history preserved
    assert all_fcf[1].is_latest is True
    assert all_fcf[1].metric_value is None  # no fabricated value
    assert all_fcf[1].data_quality_status == DataQualityStatus.MISSING
    assert all_fcf[1].supersedes_id == all_fcf[0].id
