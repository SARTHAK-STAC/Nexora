"""Explicit exception types for financial data ingestion and validation."""


class IngestionError(Exception):
    """Base error for ingestion pipeline failures."""


class DataValidationError(IngestionError):
    """Raised when an incoming financial record fails domain validation."""


class DuplicateSourceError(IngestionError):
    """Raised when a source record with the same provider/document/revision already exists."""


class RevisionConflictError(IngestionError):
    """Raised when a new statement/metric revision conflicts with existing history."""


class ProviderNotFoundError(IngestionError):
    """Raised when a requested ingestion provider is not registered."""
