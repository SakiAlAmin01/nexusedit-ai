"""
Declarative base for all persistence-layer (ORM) models.

Every model in `src/models/` inherits from `Base` so Alembic's autogenerate
can discover the full schema via a single shared metadata object.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared declarative base class for all SQLAlchemy ORM models."""

    pass
