"""SQLAlchemy 2.x declarative base and naming conventions for Alembic migrations.

Financial data rules (see docs/DATABASE_DESIGN.md):
- Use PostgreSQL NUMERIC for monetary values and ratios (never float/real).
- Store missing financial values as NULL (never default to zero).
- Distinguish standalone vs. consolidated statement scopes explicitly.
- Preserve source, reporting period, publication date, and retrieval timestamp provenance.
"""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Base class for all future SQLAlchemy ORM models."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
