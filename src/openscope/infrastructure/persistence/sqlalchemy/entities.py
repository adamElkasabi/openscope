"""Persistence adapter for the entity registry and the inventories a consolidation reads."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from openscope.infrastructure.persistence.sqlalchemy import models as db


class EntityRepository:
    """Read the tenant's entities and stage new ones inside the caller's session."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to a fresh tenant-scoped session."""
        self.session = session

    def entities(self) -> Sequence[db.Entity]:
        """Return every entity in the tenant, ordered by code."""
        return list(self.session.scalars(select(db.Entity).order_by(db.Entity.code)))

    def create(
        self,
        *,
        code: str,
        name: str,
        kind: str,
        parent_code: str | None,
        active_from_year: int | None,
        active_to_year: int | None,
        created_by: str = "",
    ) -> db.Entity:
        """Stage a new entity without committing."""
        row = db.Entity(
            code=code,
            name=name,
            kind=kind,
            parent_code=parent_code,
            active_from_year=active_from_year,
            active_to_year=active_to_year,
            created_by=created_by,
        )
        self.session.add(row)
        self.session.flush()
        return row

    def commit(self) -> None:
        """Commit at the existing workflow boundary."""
        self.session.commit()


class ConsolidationRepository:
    """Read the inventories one reporting year's roll-up consumes."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to a fresh tenant-scoped session."""
        self.session = session

    def inventories(self, year: int) -> Sequence[db.Inventory]:
        """Return every inventory filed for one year, oldest first, lines loaded on access."""
        return list(
            self.session.scalars(
                select(db.Inventory)
                .where(db.Inventory.reporting_year == year)
                .order_by(db.Inventory.id)
            )
        )
