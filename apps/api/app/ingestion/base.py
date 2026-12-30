"""Abstract provider interface for future licensed financial data sources."""

from abc import ABC, abstractmethod
from collections.abc import Sequence

from app.ingestion.schemas import (
    NormalizedCompanyInput,
    NormalizedMetricInput,
    NormalizedStatementInput,
)


class FinancialDataProvider(ABC):
    """Provider-neutral contract implemented by each data source adapter.

    No unapproved live providers are connected in Task 003A.
    """

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Unique stable identifier for this data provider."""

    @abstractmethod
    def fetch_companies(self) -> Sequence[NormalizedCompanyInput]:
        """Return normalized company identity records from this provider."""

    @abstractmethod
    def fetch_statements(self, company_identifier: str) -> Sequence[NormalizedStatementInput]:
        """Return normalized financial statement records for a company."""

    @abstractmethod
    def fetch_metrics(self, company_identifier: str) -> Sequence[NormalizedMetricInput]:
        """Return normalized financial metric records for a company."""
