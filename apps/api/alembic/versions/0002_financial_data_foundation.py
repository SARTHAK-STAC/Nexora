"""Create canonical financial data foundation tables.

Revision ID: 0002_financial_data_foundation
Revises: 0001_enable_pgvector
Create Date: 2026-12-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002_financial_data_foundation"
down_revision: str | None = "0001_enable_pgvector"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONB_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "data_sources",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("provider_name", sa.String(length=128), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("document_reference", sa.String(length=255), nullable=True),
        sa.Column("original_document_id", sa.String(length=255), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("data_revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("licensing_status", sa.String(length=32), nullable=False),
        sa.Column("attribution_notes", sa.Text(), nullable=True),
        sa.Column("content_sha256", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "data_revision >= 1",
            name=op.f("ck_data_sources_data_revision_positive"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_data_sources")),
        sa.UniqueConstraint(
            "provider_name",
            "original_document_id",
            "data_revision",
            name="uq_data_sources_provider_doc_rev",
        ),
    )
    op.create_index("ix_data_sources_provider_name", "data_sources", ["provider_name"])
    op.create_index("ix_data_sources_licensing_status", "data_sources", ["licensing_status"])

    op.create_table(
        "companies",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("nse_symbol", sa.String(length=32), nullable=True),
        sa.Column("bse_security_code", sa.String(length=16), nullable=True),
        sa.Column("isin", sa.String(length=12), nullable=True),
        sa.Column("sector", sa.String(length=128), nullable=True),
        sa.Column("industry", sa.String(length=128), nullable=True),
        sa.Column("listing_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "nse_symbol IS NOT NULL OR bse_security_code IS NOT NULL OR isin IS NOT NULL",
            name=op.f("ck_companies_at_least_one_identifier"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_companies")),
        sa.UniqueConstraint("nse_symbol", name=op.f("uq_companies_nse_symbol")),
        sa.UniqueConstraint("bse_security_code", name=op.f("uq_companies_bse_security_code")),
        sa.UniqueConstraint("isin", name=op.f("uq_companies_isin")),
    )
    op.create_index("ix_companies_name", "companies", ["name"])
    op.create_index("ix_companies_sector", "companies", ["sector"])

    op.create_table(
        "financial_statements",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("statement_type", sa.String(length=32), nullable=False),
        sa.Column("reporting_basis", sa.String(length=32), nullable=False),
        sa.Column("fiscal_year", sa.SmallInteger(), nullable=False),
        sa.Column("fiscal_quarter", sa.SmallInteger(), nullable=True),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("reporting_date", sa.Date(), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="INR"),
        sa.Column("unit_scale", sa.String(length=32), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_latest", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("supersedes_id", sa.Uuid(), nullable=True),
        sa.Column("line_items", JSONB_TYPE, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "fiscal_year BETWEEN 1900 AND 2200",
            name=op.f("ck_financial_statements_fiscal_year_range"),
        ),
        sa.CheckConstraint(
            "fiscal_quarter IS NULL OR fiscal_quarter BETWEEN 1 AND 4",
            name=op.f("ck_financial_statements_fiscal_quarter_range"),
        ),
        sa.CheckConstraint(
            "period_end >= period_start",
            name=op.f("ck_financial_statements_period_dates_ordered"),
        ),
        sa.CheckConstraint(
            "revision_number >= 1",
            name=op.f("ck_financial_statements_revision_number_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_financial_statements_company_id_companies"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["data_sources.id"],
            name=op.f("fk_financial_statements_source_id_data_sources"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["supersedes_id"],
            ["financial_statements.id"],
            name=op.f("fk_financial_statements_supersedes_id_financial_statements"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_financial_statements")),
        sa.UniqueConstraint(
            "company_id",
            "statement_type",
            "reporting_basis",
            "period_start",
            "period_end",
            "revision_number",
            name="uq_fin_stmt_company_type_basis_period_rev",
        ),
    )
    op.create_index(
        "ix_fin_stmt_lookup",
        "financial_statements",
        ["company_id", "statement_type", "reporting_basis", "is_latest", "period_end"],
    )
    op.create_index(
        "uq_fin_stmt_single_latest",
        "financial_statements",
        ["company_id", "statement_type", "reporting_basis", "period_start", "period_end"],
        unique=True,
        postgresql_where=sa.text("is_latest = true"),
        sqlite_where=sa.text("is_latest = 1"),
    )

    op.create_table(
        "financial_metrics",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("statement_id", sa.Uuid(), nullable=True),
        sa.Column("metric_key", sa.String(length=64), nullable=False),
        sa.Column("metric_value", sa.Numeric(precision=24, scale=6), nullable=True),
        sa.Column("fiscal_year", sa.SmallInteger(), nullable=False),
        sa.Column("fiscal_quarter", sa.SmallInteger(), nullable=True),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("reporting_basis", sa.String(length=32), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("unit_scale", sa.String(length=32), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_latest", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("supersedes_id", sa.Uuid(), nullable=True),
        sa.Column("data_quality_status", sa.String(length=32), nullable=False),
        sa.Column("formula_version", sa.String(length=64), nullable=True),
        sa.Column("input_references", JSONB_TYPE, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "fiscal_year BETWEEN 1900 AND 2200",
            name=op.f("ck_financial_metrics_fiscal_year_range"),
        ),
        sa.CheckConstraint(
            "fiscal_quarter IS NULL OR fiscal_quarter BETWEEN 1 AND 4",
            name=op.f("ck_financial_metrics_fiscal_quarter_range"),
        ),
        sa.CheckConstraint(
            "period_end >= period_start",
            name=op.f("ck_financial_metrics_period_dates_ordered"),
        ),
        sa.CheckConstraint(
            "revision_number >= 1",
            name=op.f("ck_financial_metrics_revision_number_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_financial_metrics_company_id_companies"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["data_sources.id"],
            name=op.f("fk_financial_metrics_source_id_data_sources"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["statement_id"],
            ["financial_statements.id"],
            name=op.f("fk_financial_metrics_statement_id_financial_statements"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["supersedes_id"],
            ["financial_metrics.id"],
            name=op.f("fk_financial_metrics_supersedes_id_financial_metrics"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_financial_metrics")),
        sa.UniqueConstraint(
            "company_id",
            "metric_key",
            "reporting_basis",
            "period_start",
            "period_end",
            "revision_number",
            name="uq_fin_metric_company_key_basis_period_rev",
        ),
    )
    op.create_index(
        "ix_fin_metric_lookup",
        "financial_metrics",
        ["company_id", "metric_key", "reporting_basis", "is_latest", "period_end"],
    )
    op.create_index(
        "uq_fin_metric_single_latest",
        "financial_metrics",
        ["company_id", "metric_key", "reporting_basis", "period_start", "period_end"],
        unique=True,
        postgresql_where=sa.text("is_latest = true"),
        sqlite_where=sa.text("is_latest = 1"),
    )


def downgrade() -> None:
    op.drop_index("uq_fin_metric_single_latest", table_name="financial_metrics")
    op.drop_index("ix_fin_metric_lookup", table_name="financial_metrics")
    op.drop_table("financial_metrics")
    op.drop_index("uq_fin_stmt_single_latest", table_name="financial_statements")
    op.drop_index("ix_fin_stmt_lookup", table_name="financial_statements")
    op.drop_table("financial_statements")
    op.drop_index("ix_companies_sector", table_name="companies")
    op.drop_index("ix_companies_name", table_name="companies")
    op.drop_table("companies")
    op.drop_index("ix_data_sources_licensing_status", table_name="data_sources")
    op.drop_index("ix_data_sources_provider_name", table_name="data_sources")
    op.drop_table("data_sources")
