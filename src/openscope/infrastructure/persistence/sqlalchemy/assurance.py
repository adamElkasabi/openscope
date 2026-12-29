"""Persistence adapter for period locks and restatements."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from openscope.infrastructure.persistence.sqlalchemy import models as db


class AssuranceRepository:
    """Read and stage assurance rows inside the caller's tenant session."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to a fresh tenant-scoped session."""
        self.session = session

    def locked_year(self, year: int) -> db.PeriodLock | None:
        """Return the lock for one year, when the year is closed."""
        return self.session.scalar(select(db.PeriodLock).where(db.PeriodLock.year == year))

    def locks(self) -> Sequence[db.PeriodLock]:
        """Return every lock in the tenant, ordered by year."""
        return list(self.session.scalars(select(db.PeriodLock).order_by(db.PeriodLock.year)))

    def restatements(self) -> Sequence[db.Restatement]:
        """Return every restatement in the tenant, ordered by id."""
        return list(self.session.scalars(select(db.Restatement).order_by(db.Restatement.id)))

    def inventory_preparers(self, year: int) -> Sequence[str]:
        """Return the distinct operators who prepared inventories for one year."""
        rows = self.session.scalars(
            select(db.Inventory.created_by).where(
                db.Inventory.reporting_year == year, db.Inventory.created_by != ""
            )
        )
        return [row for row in rows if row]

    def inventories_for(self, year: int) -> Sequence[db.Inventory]:
        """Return every inventory in one reporting year, oldest first."""
        return list(
            self.session.scalars(
                select(db.Inventory)
                .where(db.Inventory.reporting_year == year)
                .order_by(db.Inventory.id)
            )
        )

    def latest_inventory_id(self, year: int) -> int | None:
        """Return the newest inventory for one reporting year, when it exists."""
        return self.session.scalar(
            select(func.max(db.Inventory.id)).where(db.Inventory.reporting_year == year)
        )

    def lock(
        self, *, year: int, actor: str, note: str, methodology_version: str = ""
    ) -> db.PeriodLock:
        """Stage a new lock without committing."""
        row = db.PeriodLock(
            year=year, actor=actor, note=note, methodology_version=methodology_version
        )
        self.session.add(row)
        self.session.flush()
        return row

    def record_restatement(
        self,
        *,
        year: int,
        original: int | None,
        replacement: int,
        reason: str,
        actor: str,
        trigger: str = "restatement",
        methodology_version: str = "",
    ) -> db.Restatement:
        """Stage a new restatement without committing."""
        row = db.Restatement(
            year=year,
            original_inventory_id=original,
            replacement_inventory_id=replacement,
            reason=reason,
            actor=actor,
            trigger=trigger,
            methodology_version=methodology_version,
        )
        self.session.add(row)
        self.session.flush()
        return row

    def commit(self) -> None:
        """Commit at the existing workflow boundary."""
        self.session.commit()
