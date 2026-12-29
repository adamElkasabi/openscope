"""Minimal structural row, projection and transaction operations consumed by workflows."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any, Protocol

from openscope.accounting.domain.models import ActivityRecord, EmissionResult
from openscope.classify.domain.memory import SupplierMemory
from openscope.classify.domain.models import ClassifiedLine


class ResultLine(Protocol):
    """Read persisted calculation evidence without importing its ORM owner."""

    @property
    def activity_id(self) -> str:
        """Activity id at the existing workflow boundary."""
        ...

    @property
    def result(self) -> dict[str, Any]:
        """Result at the existing workflow boundary."""
        ...

    @property
    def activity(self) -> dict[str, Any]:
        """Activity at the existing workflow boundary."""
        ...


class InventoryRow(Protocol):
    """Read the reporting basis and immutable snapshot evidence."""

    @property
    def id(self) -> int:
        """Id at the existing workflow boundary."""
        ...

    @property
    def reporting_year(self) -> int | None:
        """Reporting year at the existing workflow boundary."""
        ...

    @property
    def gwp_set(self) -> str:
        """Gwp set at the existing workflow boundary."""
        ...

    @property
    def errors(self) -> list[dict[str, Any]]:
        """Errors at the existing workflow boundary."""
        ...

    @property
    def lines(self) -> Sequence[ResultLine]:
        """Lines at the existing workflow boundary."""
        ...


class RunLine(Protocol):
    """Keep the caller's mutable classified line, not a detached copy."""

    status: str
    data: dict[str, Any]


class RunRow(Protocol):
    """Read the caller's run identity and ordered classified evidence."""

    @property
    def id(self) -> int:
        """Id at the existing workflow boundary."""
        ...

    @property
    def lines(self) -> Sequence[RunLine]:
        """Lines at the existing workflow boundary."""
        ...


class Hotspot(Protocol):
    """Enrich descriptions at the original post-calculation point."""

    @property
    def activity_id(self) -> str:
        """Activity id at the existing workflow boundary."""
        ...

    description: str


class Dumpable(Protocol):
    """Serialize an already-computed projection without transport imports."""

    def model_dump(self, *, mode: str = "python") -> dict[str, Any]:
        """Model dump at the existing workflow boundary."""
        ...


class Analytics(Dumpable, Protocol):
    """Consume only the existing analytics serialization/enrichment operations."""

    @property
    def hotspots(self) -> Sequence[Hotspot]:
        """Hotspots at the existing workflow boundary."""
        ...

    @property
    def errors(self) -> Sequence[Dumpable]:
        """Errors at the existing workflow boundary."""
        ...


class InventoryStore(Protocol):
    """Stage the original inventory entities; the workflow owns the explicit commit."""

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
    ) -> InventoryRow:
        """Stage the computed inventory without committing."""
        ...

    def delete(self, row: InventoryRow) -> None:
        """Stage deletion after existing transport/history guards have passed."""
        ...

    def get(self, inventory_id: int) -> InventoryRow | None:
        """Get at the existing workflow boundary."""
        ...

    def commit(self) -> None:
        """Commit at the existing workflow boundary."""
        ...


class ClassificationStore(Protocol):
    """Persist classification, memory and audit together at their existing boundaries."""

    def memory(self) -> SupplierMemory:
        """Memory at the existing workflow boundary."""
        ...

    def save_memory(self, memory: SupplierMemory) -> None:
        """Save memory at the existing workflow boundary."""
        ...

    def stage(
        self,
        *,
        name: str,
        threshold: float,
        used_llm: bool,
        llm_usage: dict[str, Any],
        classified: Sequence[ClassifiedLine],
    ) -> RunRow:
        """Stage the classified run without committing."""
        ...

    def get(self, run_id: int) -> RunRow | None:
        """Get at the existing workflow boundary."""
        ...

    def line(self, run_id: int, line_id: str) -> RunLine | None:
        """Line at the existing workflow boundary."""
        ...

    def append_audit(self, run: RunRow, entries: list[dict[str, object]]) -> None:
        """Append audit at the existing workflow boundary."""
        ...

    def commit(self) -> None:
        """Commit at the existing workflow boundary."""
        ...


class RetentionStore(Protocol):
    """Keep the old inventory-then-run deletion/commit ownership."""

    def visitor_inventories(self, keep: int) -> Sequence[object]:
        """Visitor inventories at the existing workflow boundary."""
        ...

    def visitor_runs(self, keep: int) -> Sequence[object]:
        """Visitor runs at the existing workflow boundary."""
        ...

    def delete(self, row: object) -> None:
        """Delete at the existing workflow boundary."""
        ...

    def commit(self) -> None:
        """Commit at the existing workflow boundary."""
        ...


class DemoStore(Protocol):
    """Read existing demo snapshots before the original idempotent creation sequence."""

    def inventories(self) -> Sequence[InventoryRow]:
        """Inventories at the existing workflow boundary."""
        ...

    def run(self) -> RunRow | None:
        """Run at the existing workflow boundary."""
        ...


class Review(Protocol):
    """Validated review command attributes, not a transport DTO dependency."""

    @property
    def action(self) -> str:
        """Action at the existing workflow boundary."""
        ...

    @property
    def scope3_category(self) -> int | None:
        """Scope3 category at the existing workflow boundary."""
        ...

    @property
    def factor_id(self) -> str | None:
        """Factor id at the existing workflow boundary."""
        ...

    @property
    def note(self) -> str:
        """Note at the existing workflow boundary."""
        ...

    @property
    def reviewer(self) -> str:
        """Reviewer at the existing workflow boundary."""
        ...


class Export(Protocol):
    """Validated inventory-export options."""

    @property
    def name(self) -> str:
        """Name at the existing workflow boundary."""
        ...

    @property
    def gwp_set(self) -> str:
        """Gwp set at the existing workflow boundary."""
        ...

    @property
    def reporting_year(self) -> int | None:
        """Reporting year at the existing workflow boundary."""
        ...


class RetentionConfiguration(Protocol):
    """Read live public-demo fields only at their original conditional points."""

    @property
    def public_demo(self) -> bool:
        """Read whether visitor retention is enabled."""
        ...

    @property
    def demo_max_uploads(self) -> int:
        """Read the cap only after the public-demo guard succeeds."""
        ...


class PeriodLockRow(Protocol):
    """Read the immutable evidence that one reporting year is closed."""

    @property
    def year(self) -> int:
        """Locked reporting year."""
        ...

    @property
    def actor(self) -> str:
        """Operator who closed the year."""
        ...

    @property
    def note(self) -> str:
        """Reason recorded when the year was closed."""
        ...

    @property
    def methodology_version(self) -> str:
        """Accounting methodology version in force when the year was closed."""
        ...

    @property
    def created_at(self) -> datetime:
        """Moment the year was closed."""
        ...


class RestatementRow(Protocol):
    """Read an immutable replacement of a locked-year inventory."""

    @property
    def year(self) -> int:
        """Restated reporting year."""
        ...

    @property
    def original_inventory_id(self) -> int | None:
        """Inventory the restatement supersedes, when one existed."""
        ...

    @property
    def replacement_inventory_id(self) -> int:
        """Inventory created by the restatement."""
        ...

    @property
    def reason(self) -> str:
        """Stated reason for the restatement."""
        ...

    @property
    def actor(self) -> str:
        """Operator who recorded the restatement."""
        ...

    @property
    def trigger(self) -> str:
        """``restatement`` for a corrected figure, ``recalculation`` for a re-run year."""
        ...

    @property
    def methodology_version(self) -> str:
        """Accounting methodology version used by the replacement inventory."""
        ...

    @property
    def created_at(self) -> datetime:
        """Moment the restatement was recorded."""
        ...


class AssuranceStore(Protocol):
    """Persist period locks and restatements; the workflow owns the explicit commit."""

    def locked_year(self, year: int) -> PeriodLockRow | None:
        """Return the lock for one year, when the year is closed."""
        ...

    def locks(self) -> Sequence[PeriodLockRow]:
        """Return every lock in the tenant, ordered by year."""
        ...

    def restatements(self) -> Sequence[RestatementRow]:
        """Return every restatement in the tenant, ordered by id."""
        ...

    def latest_inventory_id(self, year: int) -> int | None:
        """Return the newest inventory for one reporting year, when it exists."""
        ...

    def inventory_preparers(self, year: int) -> Sequence[str]:
        """Return the operators who prepared inventories for one reporting year."""
        ...

    def lock(
        self, *, year: int, actor: str, note: str, methodology_version: str = ""
    ) -> PeriodLockRow:
        """Stage a new lock without committing."""
        ...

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
    ) -> RestatementRow:
        """Stage a new restatement without committing."""
        ...

    def commit(self) -> None:
        """Commit at the existing workflow boundary."""
        ...


class EntityRow(Protocol):
    """Read one registered reporting entity."""

    @property
    def id(self) -> int:
        """Entity id at the existing workflow boundary."""
        ...

    @property
    def code(self) -> str:
        """Stable entity code, matched against activity site names."""
        ...

    @property
    def name(self) -> str:
        """Display name."""
        ...

    @property
    def kind(self) -> str:
        """``legal_entity`` or ``site``."""
        ...

    @property
    def parent_code(self) -> str | None:
        """Parent legal entity code, when the entity is grouped."""
        ...

    @property
    def active_from_year(self) -> int | None:
        """First reporting year the entity exists in, when bounded."""
        ...

    @property
    def active_to_year(self) -> int | None:
        """Last reporting year the entity exists in, when bounded."""
        ...

    @property
    def created_by(self) -> str:
        """Operator who registered the entity."""
        ...


class EntityStore(Protocol):
    """Read and stage entities; the workflow owns the explicit commit."""

    def entities(self) -> Sequence[EntityRow]:
        """Return every entity in the tenant, ordered by code."""
        ...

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
    ) -> EntityRow:
        """Stage a new entity without committing."""
        ...

    def commit(self) -> None:
        """Commit at the existing workflow boundary."""
        ...
