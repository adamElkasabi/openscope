"""Assurance feature HTTP projection and adapter composition; no SQL or role policy."""

from __future__ import annotations

from typing import cast

from sqlalchemy.orm import Session

import openscope.infrastructure.persistence.sqlalchemy.models as db__models
from openscope.infrastructure.persistence.sqlalchemy import assurance as assurance_repository
from openscope.interfaces.api.schemas import assurance as assurance_schemas
from openscope.workspace.application import assurance as assurance_cases
from openscope.workspace.application.errors import Conflict as Conflict
from openscope.workspace.application.ports import PeriodLockRow, RestatementRow


class Assurance:
    """Consumed closure/restatement boundary over native application use cases."""

    @staticmethod
    def lock_period(
        session: Session, *, year: int, actor: str, note: str = ""
    ) -> db__models.PeriodLock:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return cast(
            db__models.PeriodLock,
            assurance_cases.lock_period(
                assurance_repository.AssuranceRepository(session),
                year=year,
                actor=actor,
                note=note,
            ),
        )

    @staticmethod
    def periods(session: Session) -> assurance_cases.Periods:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return assurance_cases.periods(assurance_repository.AssuranceRepository(session))

    @staticmethod
    def is_locked(session: Session, year: int | None) -> bool:
        """Report whether a reporting year is closed."""
        return assurance_cases.is_locked(assurance_repository.AssuranceRepository(session), year)

    @staticmethod
    def previous_inventory(session: Session, year: int) -> int | None:
        """Return the inventory a restatement in this year would supersede."""
        return assurance_cases.previous_inventory(
            assurance_repository.AssuranceRepository(session), year
        )

    @staticmethod
    def restate(
        session: Session,
        *,
        year: int,
        original: int | None,
        replacement: int,
        reason: str,
        actor: str,
    ) -> db__models.Restatement:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return cast(
            db__models.Restatement,
            assurance_cases.restate(
                assurance_repository.AssuranceRepository(session),
                year=year,
                original=original,
                replacement=replacement,
                reason=reason,
                actor=actor,
            ),
        )

    @staticmethod
    def lock_out(row: PeriodLockRow) -> assurance_schemas.PeriodLockOut:
        """Retain the existing lock out transport/composition boundary."""
        return assurance_schemas.PeriodLockOut(
            year=row.year, actor=row.actor, note=row.note, created_at=row.created_at
        )

    @staticmethod
    def restatement_out(row: RestatementRow) -> assurance_schemas.RestatementOut:
        """Retain the existing restatement out transport/composition boundary."""
        return assurance_schemas.RestatementOut(
            year=row.year,
            original_inventory_id=row.original_inventory_id,
            replacement_inventory_id=row.replacement_inventory_id,
            reason=row.reason,
            actor=row.actor,
            created_at=row.created_at,
        )

    def periods_out(self, session: Session) -> assurance_schemas.PeriodsOut:
        """Project every closure and restatement for the tenant."""
        recorded = self.periods(session)
        return assurance_schemas.PeriodsOut(
            locks=[self.lock_out(row) for row in recorded.locks],
            restatements=[self.restatement_out(row) for row in recorded.restatements],
        )
