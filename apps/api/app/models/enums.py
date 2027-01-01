"""Domain enumerations for canonical financial data models."""

from enum import StrEnum


class ListingStatus(StrEnum):
    """Exchange listing lifecycle status for a company."""

    ACTIVE = "active"
    SUSPENDED = "suspended"
    DELISTED = "delisted"


class StatementType(StrEnum):
    """Canonical financial statement category."""

    INCOME_STATEMENT = "income_statement"
    BALANCE_SHEET = "balance_sheet"
    CASH_FLOW = "cash_flow"


class ReportingBasis(StrEnum):
    """Accounting consolidation scope — never mix standalone and consolidated figures."""

    STANDALONE = "standalone"
    CONSOLIDATED = "consolidated"


class UnitScale(StrEnum):
    """Explicit unit/scale attached to financial statements and metrics."""

    INR_ACTUAL = "INR_ACTUAL"
    INR_THOUSAND = "INR_THOUSAND"
    INR_LAKH = "INR_LAKH"
    INR_CRORE = "INR_CRORE"
    USD_ACTUAL = "USD_ACTUAL"
    USD_MILLION = "USD_MILLION"
    RATIO = "RATIO"
    PERCENT = "PERCENT"
    PER_SHARE = "PER_SHARE"


class SourceType(StrEnum):
    """Origin category for a financial data source."""

    COMPANY_IR = "company_ir"
    NSE_FILING = "nse_filing"
    BSE_FILING = "bse_filing"
    ANNUAL_REPORT = "annual_report"
    QUARTERLY_FILING = "quarterly_filing"
    LICENSED_API = "licensed_api"
    SYNTHETIC_TEST_FIXTURE = "synthetic_test_fixture"


class VerificationStatus(StrEnum):
    """Verification state of an ingested source record."""

    UNVERIFIED = "unverified"
    PENDING_REVIEW = "pending_review"
    VERIFIED = "verified"
    DISPUTED = "disputed"


class LicensingStatus(StrEnum):
    """Commercial licensing / redistribution status of a source."""

    PENDING_REVIEW = "pending_review"
    PUBLIC_FILING = "public_filing"
    LICENSED = "licensed"
    RESTRICTED_LINK_ONLY = "restricted_link_only"
    SYNTHETIC_ONLY = "synthetic_only"


class DataQualityStatus(StrEnum):
    """Provenance and quality classification for a stored financial metric."""

    REPORTED = "reported"
    CALCULATED = "calculated"
    ESTIMATED = "estimated"
    REVISED = "revised"
    UNVERIFIED = "unverified"
    MISSING = "missing"


class UserRole(StrEnum):
    """Authorization role for authenticated NEXORA users."""

    USER = "user"
    ADMIN = "admin"
