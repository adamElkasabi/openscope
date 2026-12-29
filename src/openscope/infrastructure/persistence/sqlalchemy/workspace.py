"""Native borrowed-session workspace repositories; no orchestration, settings or transport."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, cast

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from openscope.accounting.domain.models import ActivityRecord, EmissionResult
from openscope.classify.domain import models as cl
from openscope.classify.domain.memory import MemoryEntry, SupplierMemory
from openscope.infrastructure.persistence.sqlalchemy import models as db
from openscope.workspace.application.ports import InventoryRow, RunRow


class InventoryRepository:
    """Stage inventory evidence on the exact borrowed transaction."""

    def __init__(self, session: Session) -> None:
        """Borrow the caller session without changing its lifetime."""
        self.session = session

    def get(self, inventory_id: int) -> db.Inventory | None:
        """Retain the tenant-visible primary-key lookup."""
        return self.session.get(db.Inventory, inventory_id)

    def stage(
        self,
        *,
        name: str,
        source: str,
        gwp_set: str,
        reporting_year: int | None,
        summary: dict[str, Any],
        errors: list[dict[str, Any]],
        results: Sequence[EmissionResult],
        activities: dict[str, ActivityRecord],
        created_by: str = "",
        evidence: Sequence[dict[str, str]] = (),
    ) -> db.Inventory:
        """Stage the original inventory and result lines without an implicit commit."""
        row = db.Inventory(
            name=name,
            source=source,
            gwp_set=gwp_set,
            reporting_year=reporting_year,
            summary=summary,
            errors=errors,
            created_by=created_by,
        )
        for index, r in enumerate(results):
            row.lines.append(
                db.ResultLine(
                    activity_id=r.activity_id,
                    scope=int(r.scope),
                    co2e_kg=r.co2e_kg,
                    activity=activities[r.activity_id].model_dump(mode="json"),
                    result=r.model_dump(mode="json"),
                    evidence=dict(evidence[index]) if index < len(evidence) else None,
                )
            )
        self.session.add(row)
        return row

    def listing(self) -> Sequence[db.Inventory]:
        """Retain the HTTP list's descending primary-key order."""
        return self.session.scalars(select(db.Inventory).order_by(db.Inventory.id.desc())).all()

    def protected(self, inventory_id: int) -> bool:
        """Keep state-before-link lookup and original short circuit before deletion."""
        return bool(
            self.session.scalar(
                select(db.SupplierInventoryState).where(
                    or_(
                        db.SupplierInventoryState.root_id == inventory_id,
                        db.SupplierInventoryState.head_id == inventory_id,
                    )
                )
            )
            or self.session.get(db.SupplierInventoryLink, inventory_id)
        )

    def delete(self, row: InventoryRow) -> None:
        """Stage the original inventory/cascade deletion; never commit implicitly."""
        self.session.delete(cast(db.Inventory, row))

    def commit(self) -> None:
        """Commit only at the explicit workflow boundary."""
        self.session.commit()


def run_line_row(c: cl.ClassifiedLine) -> db.RunLine:
    """Serialize one classified line with its original constructor fields."""
    return db.RunLine(
        line_id=c.line.line_id,
        status=c.status.value,
        amount=c.line.amount,
        data=c.model_dump(mode="json"),
    )


class ClassificationRepository:
    """Keep classification, review memory and audit on the borrowed transaction."""

    def __init__(
        self, session: Session, make_line: Callable[[cl.ClassifiedLine], db.RunLine] = run_line_row
    ) -> None:
        """Borrow the caller session and optional live compatibility line factory."""
        self.session, self.make_line = session, make_line

    def memory(self) -> SupplierMemory:
        """Read the original tenant memory set."""
        rows = self.session.scalars(select(db.SupplierMemoryRow)).all()
        return SupplierMemory({r.key: MemoryEntry.model_validate(r.data) for r in rows})

    def save_memory(self, memory: SupplierMemory) -> None:
        """Merge memory entries under the original tenant/default key."""
        for key, entry in memory.entries.items():
            self.session.merge(
                db.SupplierMemoryRow(
                    tenant_id=self.session.info.get("tenant_id", "legacy"),
                    key=key,
                    data=entry.model_dump(mode="json"),
                )
            )

    def stage(
        self,
        *,
        name: str,
        threshold: float,
        used_llm: bool,
        llm_usage: dict[str, Any],
        classified: Sequence[cl.ClassifiedLine],
    ) -> db.ClassificationRun:
        """Stage the original run/lines, without committing or pruning."""
        run = db.ClassificationRun(
            name=name, threshold=threshold, used_llm=used_llm, llm_usage=llm_usage
        )
        for c in classified:
            run.lines.append(self.make_line(c))
        self.session.add(run)
        return run

    def listing(self) -> Sequence[db.ClassificationRun]:
        """Retain the HTTP list's descending run primary-key order."""
        return self.session.scalars(
            select(db.ClassificationRun).order_by(db.ClassificationRun.id.desc())
        ).all()

    def get(self, run_id: int) -> db.ClassificationRun | None:
        """Read the original tenant-visible run by primary key."""
        return self.session.get(db.ClassificationRun, run_id)

    def line(self, run_id: int, line_id: str) -> db.RunLine | None:
        """Keep the original two predicates and first-row semantics, without new locks."""
        return self.session.scalars(
            select(db.RunLine).where(db.RunLine.run_id == run_id, db.RunLine.line_id == line_id)
        ).first()

    def append_audit(self, run: RunRow, entries: list[dict[str, object]]) -> None:
        """Append original audit constructors in order, without an extra flush."""
        row = cast(db.ClassificationRun, run)
        for e in entries:
            row.audit.append(
                db.AuditEntry(
                    line_id=str(e["line_id"]),
                    timestamp=str(e["timestamp"]),
                    reviewer=str(e["reviewer"]),
                    action=str(e["action"]),
                    before=dict(cast(dict[str, Any], e["before"])),
                    after=dict(cast(dict[str, Any], e["after"])),
                    note=str(e["note"]),
                )
            )

    def counts(self, run_id: int) -> Sequence[tuple[str, int, float | None]]:
        """Keep status grouping, ABS-before-SUM and the original aggregate query order."""
        return cast(
            Sequence[tuple[str, int, float | None]],
            self.session.execute(
                select(db.RunLine.status, func.count(), func.sum(func.abs(db.RunLine.amount)))
                .where(db.RunLine.run_id == run_id)
                .group_by(db.RunLine.status)
            ).all(),
        )

    def commit(self) -> None:
        """Commit only at the explicit workflow boundary."""
        self.session.commit()


class RetentionRepository:
    """Read/delete the original visitor sets, retaining existing tenant criteria."""

    def __init__(self, session: Session) -> None:
        """Borrow the original transaction."""
        self.session = session

    def visitor_inventories(self, keep: int) -> Sequence[db.Inventory]:
        """Keep source exclusion, descending ID order and offset without a new limit."""
        return self.session.scalars(
            select(db.Inventory)
            .where(db.Inventory.source != "demo")
            .order_by(db.Inventory.id.desc())
            .offset(keep)
        ).all()

    def visitor_runs(self, keep: int) -> Sequence[db.ClassificationRun]:
        """Keep database-native LIKE semantics and the original offset."""
        return self.session.scalars(
            select(db.ClassificationRun)
            .where(db.ClassificationRun.name.not_like("Demo:%"))
            .order_by(db.ClassificationRun.id.desc())
            .offset(keep)
        ).all()

    def delete(self, row: object) -> None:
        """Stage cascade deletion of the same live ORM object."""
        self.session.delete(row)

    def commit(self) -> None:
        """Retain the workflow's conditional explicit commit."""
        self.session.commit()


class DemoRepository:
    """Read demo inventories/runs without adding locks or uniqueness constraints."""

    def __init__(self, session: Session) -> None:
        """Borrow the original caller session."""
        self.session = session

    def inventories(self) -> Sequence[db.Inventory]:
        """Keep original unordered source selection for reporting-year overwrite semantics."""
        return self.session.scalars(select(db.Inventory).where(db.Inventory.source == "demo")).all()

    def run(self) -> db.ClassificationRun | None:
        """Keep the first matching run without introducing ordering."""
        return self.session.scalars(
            select(db.ClassificationRun).where(db.ClassificationRun.name.like("Demo:%"))
        ).first()
