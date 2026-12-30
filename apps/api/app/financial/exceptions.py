"""Explicit exceptions raised by the deterministic financial calculation engine."""


class CalculationError(Exception):
    """Base exception for financial calculation engine errors."""


class CurrencyMismatchError(CalculationError):
    """Raised when attempting to combine values reported in different currencies."""


class UnitScaleError(CalculationError):
    """Raised when unit scales are incompatible for exact Decimal normalization."""


class BasisMismatchError(CalculationError):
    """Raised when standalone and consolidated statements are mixed."""
