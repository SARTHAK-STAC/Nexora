"""Simple registry for provider-neutral financial data adapters."""

from app.ingestion.base import FinancialDataProvider
from app.ingestion.exceptions import ProviderNotFoundError


class ProviderRegistry:
    """In-memory registry mapping provider names to FinancialDataProvider instances."""

    def __init__(self) -> None:
        self._providers: dict[str, FinancialDataProvider] = {}

    def register(self, provider: FinancialDataProvider) -> None:
        """Register a provider adapter by its unique provider_name."""
        key = provider.provider_name.strip().lower()
        if not key:
            raise ValueError("Provider name cannot be empty.")
        self._providers[key] = provider

    def get(self, provider_name: str) -> FinancialDataProvider:
        """Retrieve a registered provider or raise ProviderNotFoundError."""
        key = provider_name.strip().lower()
        provider = self._providers.get(key)
        if provider is None:
            raise ProviderNotFoundError(f"Ingestion provider '{provider_name}' is not registered.")
        return provider

    def list_names(self) -> list[str]:
        """Return sorted names of all registered providers."""
        return sorted(self._providers.keys())
