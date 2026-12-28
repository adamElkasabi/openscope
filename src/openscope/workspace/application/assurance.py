"""Reporting-period closure and restatement workflows, without ORM or HTTP.

A locked year is closed for assurance: existing inventories in it cannot be
deleted and new calculations for it must say what they restate. Every lock and
restatement is its own immutable row, so an assurer can see who closed a year,
when, and why a figure changed afterwards.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from openscope.workspace.application.errors import Conflict
from openscope.workspace.application.ports import (
    AssuranceStore,
    PeriodLockRow,
    RestatementRow,
)

MIN_YEAR = 1900
MAX_YEAR = 2200


@dataclass(frozen=True)
class Periods:
    """Closed years and restatements for one tenant."""

    locks: Sequence[PeriodLockRow]
    restatements: Sequence[RestatementRow]


def _validate_year(year: int) -> None:
    if not MIN_YEAR <= year <= MAX_YEAR:
        raise Conflict(f"{year} is outside the supported reporting years")


def lock_period(store: AssuranceStore, *, year: int, actor: str, note: str = "") -> PeriodLockRow:
    """Close one reporting year and commit; a closed year cannot be closed twice."""
    _validate_year(year)
    if store.locked_year(year) is not None:
        raise Conflict(f"{year} is already locked")
    row = store.lock(year=year, actor=actor, note=note.strip())
    store.commit()
    return row


def periods(store: AssuranceStore) -> Periods:
    """Project every recorded lock and restatement without writing."""
    return Periods(locks=store.locks(), restatements=store.restatements())


def is_locked(store: AssuranceStore, year: int | None) -> bool:
    """Report whether a year is closed; a missing year is never locked."""
    return year is not None and store.locked_year(year) is not None


def previous_inventory(store: AssuranceStore, year: int) -> int | None:
    """Return the inventory a restatement in this year would supersede."""
    return store.latest_inventory_id(year)


def restate(
    store: AssuranceStore,
    *,
    year: int,
    original: int | None,
    replacement: int,
    reason: str,
    actor: str,
) -> RestatementRow:
    """Record why a closed year gained a new inventory and commit."""
    text = reason.strip()
    if not text:
        raise Conflict("A restatement requires a stated reason")
    row = store.record_restatement(
        year=year, original=original, replacement=replacement, reason=text, actor=actor
    )
    store.commit()
    return row
