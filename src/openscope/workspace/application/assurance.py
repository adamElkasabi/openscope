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


def lock_period(
    store: AssuranceStore,
    *,
    year: int,
    actor: str,
    note: str = "",
    methodology_version: str = "",
    enforce_segregation: bool = False,
) -> PeriodLockRow:
    """Close one reporting year and commit.

    A year can be closed once. Where identities exist, the preparer of the year's
    inventories cannot also be the approver: closing needs a second person. Shared
    deployments have one operator by definition, so the caller turns that check off.
    """
    _validate_year(year)
    if store.locked_year(year) is not None:
        raise Conflict(f"{year} is already locked")
    preparers = (
        {name for name in store.inventory_preparers(year) if name} if enforce_segregation else set()
    )
    if enforce_segregation and actor and preparers == {actor}:
        raise Conflict(
            f"{actor} prepared every inventory in {year}; a second approver must close it"
        )
    row = store.lock(
        year=year, actor=actor, note=note.strip(), methodology_version=methodology_version
    )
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
    trigger: str = "restatement",
    methodology_version: str = "",
) -> RestatementRow:
    """Record why a year gained a new inventory and commit.

    ``trigger`` is ``restatement`` for a figure corrected inside a closed year and
    ``recalculation`` for a prior year re-run under current factors, which is legitimate
    whether or not the year was closed.
    """
    text = reason.strip()
    if not text:
        raise Conflict("A restatement requires a stated reason")
    row = store.record_restatement(
        year=year,
        original=original,
        replacement=replacement,
        reason=text,
        actor=actor,
        trigger=trigger,
        methodology_version=methodology_version,
    )
    store.commit()
    return row
