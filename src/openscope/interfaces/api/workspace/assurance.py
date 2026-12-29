"""Assurance feature HTTP projection and adapter composition; no SQL or role policy."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any, cast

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
        session: Session,
        *,
        year: int,
        actor: str,
        note: str = "",
        methodology_version: str = "",
        enforce_segregation: bool = False,
    ) -> db__models.PeriodLock:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return cast(
            db__models.PeriodLock,
            assurance_cases.lock_period(
                assurance_repository.AssuranceRepository(session),
                year=year,
                actor=actor,
                note=note,
                methodology_version=methodology_version,
                enforce_segregation=enforce_segregation,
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
        trigger: str = "restatement",
        methodology_version: str = "",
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
                trigger=trigger,
                methodology_version=methodology_version,
            ),
        )

    @staticmethod
    def lock_out(row: PeriodLockRow) -> assurance_schemas.PeriodLockOut:
        """Retain the existing lock out transport/composition boundary."""
        return assurance_schemas.PeriodLockOut(
            year=row.year,
            actor=row.actor,
            note=row.note,
            methodology_version=row.methodology_version,
            created_at=row.created_at,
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
            trigger=row.trigger,
            methodology_version=row.methodology_version,
            created_at=row.created_at,
        )

    def periods_out(self, session: Session) -> assurance_schemas.PeriodsOut:
        """Project every closure and restatement for the tenant."""
        recorded = self.periods(session)
        return assurance_schemas.PeriodsOut(
            locks=[self.lock_out(row) for row in recorded.locks],
            restatements=[self.restatement_out(row) for row in recorded.restatements],
        )

    def bundle(self, session: Session, year: int) -> assurance_schemas.AssuranceBundleOut:
        """Assemble the evidence bundle for one reporting year, digest included."""
        repository = assurance_repository.AssuranceRepository(session)
        lock_row = repository.locked_year(year)
        recorded = self.periods(session)
        inventories = [
            assurance_schemas.BundleInventoryOut(
                id=row.id,
                name=row.name,
                source=row.source,
                gwp_set=row.gwp_set,
                created_by=row.created_by,
                created_at=row.created_at,
                total_tco2e=float((row.summary.get("totals") or {}).get("total_tco2e", 0.0)),
                lines=[
                    assurance_schemas.BundleLineOut(
                        activity_id=line.activity_id,
                        scope=line.scope,
                        co2e_kg=line.co2e_kg,
                        factor_id=line.result.get("factor_id", ""),
                        factor_source=line.result.get("factor_source", ""),
                        evidence=line.evidence,
                    )
                    for line in row.lines
                ],
            )
            for row in repository.inventories_for(year)
        ]
        restatements = [
            self.restatement_out(row) for row in recorded.restatements if row.year == year
        ]
        lock = self.lock_out(lock_row) if lock_row is not None else None
        content: dict[str, Any] = {
            "year": year,
            "locked": lock is not None,
            "lock": lock.model_dump(mode="json") if lock is not None else None,
            "restatements": [row.model_dump(mode="json") for row in restatements],
            "inventories": [row.model_dump(mode="json") for row in inventories],
            "methodology_version": (lock_row.methodology_version if lock_row is not None else ""),
        }
        digest = hashlib.sha256(
            json.dumps(content, sort_keys=True, separators=(",", ":"), default=str).encode()
        ).hexdigest()
        return assurance_schemas.AssuranceBundleOut(
            **content,
            generated_at=datetime.now(UTC),
            sha256=digest,
        )
