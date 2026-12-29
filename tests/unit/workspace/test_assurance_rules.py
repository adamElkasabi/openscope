"""Closure and restatement rules, exercised without a database or HTTP transport."""

from dataclasses import dataclass, field
from datetime import UTC, datetime

import pytest

from openscope.workspace.application import assurance
from openscope.workspace.application.errors import Conflict


@dataclass
class FakeLock:
    """A staged lock row."""

    year: int
    actor: str
    note: str
    methodology_version: str
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class FakeRestatement:
    """A staged restatement row."""

    year: int
    original: int | None
    replacement: int
    reason: str
    actor: str
    trigger: str
    methodology_version: str
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def original_inventory_id(self) -> int | None:
        """Superseded inventory, absent when the year had none."""
        return self.original

    @property
    def replacement_inventory_id(self) -> int:
        """Replacement inventory id."""
        return self.replacement


class FakeStore:
    """Record staged closures and restatements, and answer the questions they ask of it."""

    def __init__(self, *, preparers: list[str] | None = None) -> None:
        self.lock_rows: list[FakeLock] = []
        self.restatement_rows: list[FakeRestatement] = []
        self.preparers = preparers or []
        self.commits = 0

    def locked_year(self, year: int) -> FakeLock | None:
        """Return the staged lock for a year, if any."""
        return next((row for row in self.lock_rows if row.year == year), None)

    def locks(self) -> list[FakeLock]:
        """Return staged locks."""
        return list(self.lock_rows)

    def restatements(self) -> list[FakeRestatement]:
        """Return staged restatements."""
        return list(self.restatement_rows)

    def latest_inventory_id(self, year: int) -> int | None:
        """Return a synthetic newest inventory id."""
        return 7 if year else None

    def inventory_preparers(self, year: int) -> list[str]:
        """Return the operators who prepared the year."""
        return list(self.preparers)

    def lock(self, *, year: int, actor: str, note: str, methodology_version: str = "") -> FakeLock:
        """Stage a lock."""
        row = FakeLock(year, actor, note, methodology_version)
        self.lock_rows.append(row)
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
    ) -> FakeRestatement:
        """Stage a restatement."""
        row = FakeRestatement(
            year, original, replacement, reason, actor, trigger, methodology_version
        )
        self.restatement_rows.append(row)
        return row

    def commit(self) -> None:
        """Count commits instead of writing them."""
        self.commits += 1


def test_a_year_can_only_be_closed_once() -> None:
    store = FakeStore()
    assurance.lock_period(store, year=2025, actor="admin@example.test", note="filed")
    with pytest.raises(Conflict):
        assurance.lock_period(store, year=2025, actor="admin@example.test")
    assert store.commits == 1


def test_preparer_cannot_be_the_approver() -> None:
    store = FakeStore(preparers=["preparer@example.test"])
    with pytest.raises(Conflict) as error:
        assurance.lock_period(
            store,
            year=2025,
            actor="preparer@example.test",
            enforce_segregation=True,
        )
    assert "second approver" in str(error.value)
    assert store.commits == 0


def test_a_second_person_closes_a_single_preparer_year() -> None:
    store = FakeStore(preparers=["preparer@example.test"])
    row = assurance.lock_period(
        store,
        year=2025,
        actor="approver@example.test",
        enforce_segregation=True,
        methodology_version="m1",
    )
    assert row.actor == "approver@example.test"
    assert row.methodology_version == "m1"
    assert store.commits == 1


def test_shared_mode_is_exempt_from_segregation() -> None:
    store = FakeStore(preparers=["shared-mode"])
    row = assurance.lock_period(store, year=2025, actor="shared-mode")
    assert row.year == 2025
    assert store.commits == 1


def test_recalculation_is_recorded_even_without_a_closure() -> None:
    store = FakeStore()
    assert assurance.is_locked(store, 2023) is False
    row = assurance.restate(
        store,
        year=2023,
        original=7,
        replacement=8,
        reason="factor refresh",
        actor="preparer@example.test",
        trigger="recalculation",
    )
    assert row.trigger == "recalculation"
    assert store.commits == 1


def test_a_restatement_needs_a_reason() -> None:
    store = FakeStore()
    with pytest.raises(Conflict):
        assurance.restate(
            store, year=2025, original=1, replacement=2, reason="  ", actor="a@example.test"
        )
    assert store.commits == 0


def test_years_outside_the_supported_range_are_refused() -> None:
    store = FakeStore()
    with pytest.raises(Conflict):
        assurance.lock_period(store, year=1800, actor="admin@example.test")
    assert store.commits == 0


def test_projection_returns_what_was_recorded() -> None:
    store = FakeStore()
    assurance.lock_period(store, year=2020, actor="admin@example.test")
    projection = assurance.periods(store)
    assert [row.year for row in projection.locks] == [2020]
    assert projection.restatements == []
