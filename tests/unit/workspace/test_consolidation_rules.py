"""Entity-registry and consolidation rules, exercised without a database or HTTP transport."""

from dataclasses import dataclass, field
from typing import Any

import pytest

from openscope.workspace.application import consolidation
from openscope.workspace.application.errors import Conflict


@dataclass
class FakeEntity:
    """A staged entity row."""

    code: str
    name: str
    kind: str = "legal_entity"
    parent_code: str | None = None
    active_from_year: int | None = None
    active_to_year: int | None = None
    created_by: str = ""
    id: int = 1


class FakeEntityStore:
    """Record staged entities and answer the questions the rules ask of them."""

    def __init__(self, rows: list[FakeEntity] | None = None) -> None:
        self.rows = rows or []
        self.commits = 0

    def entities(self) -> list[FakeEntity]:
        """Return the staged entity rows."""
        return list(self.rows)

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
    ) -> FakeEntity:
        """Stage one entity."""
        row = FakeEntity(
            code=code,
            name=name,
            kind=kind,
            parent_code=parent_code,
            active_from_year=active_from_year,
            active_to_year=active_to_year,
            created_by=created_by,
            id=len(self.rows) + 1,
        )
        self.rows.append(row)
        return row

    def commit(self) -> None:
        """Count commits instead of writing them."""
        self.commits += 1


@dataclass
class FakeLine:
    """A stored result line."""

    activity_id: str
    scope: int
    co2e_kg: float
    site: str | None
    result: dict[str, Any] = field(init=False)
    activity: dict[str, Any] = field(init=False)

    supplier: str = ""

    def __post_init__(self) -> None:
        self.result = {
            "activity_id": self.activity_id,
            "scope": self.scope,
            "co2e_kg": self.co2e_kg,
            "site": self.site,
            "supplier": self.supplier,
        }
        self.activity = {"activity_id": self.activity_id, "site": self.site}


@dataclass
class FakeInventory:
    """A stored inventory with its lines."""

    id: int
    lines: list[FakeLine]
    reporting_year: int | None = 2025
    gwp_set: str = "AR6"
    errors: list[dict[str, Any]] = field(default_factory=list)


def _line(
    activity_id: str, scope: int, kg: float, site: str | None, supplier: str = ""
) -> FakeLine:
    return FakeLine(activity_id=activity_id, scope=scope, co2e_kg=kg, site=site, supplier=supplier)


def test_entity_codes_are_unique_regardless_of_case() -> None:
    store = FakeEntityStore([FakeEntity(code="DE01", name="Berlin")])
    with pytest.raises(Conflict):
        consolidation.create(store, consolidation.EntityDraft(code="de01", name="Duplicate"))
    assert store.commits == 0


def test_a_parent_must_exist_and_be_a_legal_entity() -> None:
    store = FakeEntityStore([FakeEntity(code="SITE-1", name="Plant", kind="site")])
    with pytest.raises(Conflict):
        consolidation.create(
            store, consolidation.EntityDraft(code="DE02", name="Munich", parent_code="NOPE")
        )
    with pytest.raises(Conflict):
        consolidation.create(
            store, consolidation.EntityDraft(code="DE02", name="Munich", parent_code="site-1")
        )
    assert store.commits == 0


def test_malformed_codes_and_inverted_years_are_refused() -> None:
    store = FakeEntityStore()
    with pytest.raises(Conflict):
        consolidation.create(store, consolidation.EntityDraft(code="bad code", name="x"))
    with pytest.raises(Conflict):
        consolidation.create(
            store,
            consolidation.EntityDraft(
                code="DE03", name="Hamburg", active_from_year=2030, active_to_year=2020
            ),
        )
    assert store.commits == 0


def test_a_valid_entity_is_registered_with_its_actor() -> None:
    store = FakeEntityStore([FakeEntity(code="HOLD", name="Holdings")])
    row = consolidation.create(
        store,
        consolidation.EntityDraft(code="DE01", name="Berlin", parent_code="hold"),
        actor="operator@example.test",
    )
    assert row.code == "DE01" and row.parent_code == "hold"
    assert row.created_by == "operator@example.test"
    assert store.commits == 1


def test_consolidation_rolls_up_entities_and_reports_the_rest() -> None:
    entities = [
        FakeEntity(code="DE01", name="Berlin"),
        FakeEntity(code="DE02", name="Munich", active_from_year=2026),
    ]
    inventories = [
        FakeInventory(
            id=1,
            lines=[
                _line("A", 1, 1_000_000, "DE01"),
                _line("B", 2, 2_000_000, "DE01"),
                _line("C", 3, 500_000, "Nowhere"),
            ],
        ),
        FakeInventory(id=2, lines=[_line("D", 3, 250_000, "DE02")]),
    ]
    rolled = consolidation.consolidate(entities, inventories, 2025)
    assert rolled.total_tco2e == 3_750
    assert rolled.by_entity == {"DE01": 3_000}  # DE02 is not active in 2025
    assert rolled.by_scope == {1: 1_000, 2: 2_000, 3: 750}
    assert rolled.unmapped_sites == ("DE02", "Nowhere")  # sorted: a 2026 entity, and no match
    assert rolled.unmapped_tco2e == 750
    assert rolled.sites[0].site == "DE01" and rolled.sites[0].lines == 2


def test_an_activity_filed_twice_is_reported_as_a_duplicate() -> None:
    entities = [FakeEntity(code="DE01", name="Berlin")]
    inventories = [
        FakeInventory(id=1, lines=[_line("A", 1, 1_000_000, "DE01")]),
        FakeInventory(id=2, lines=[_line("A", 1, 1_000_000, "DE01")]),
    ]
    rolled = consolidation.consolidate(entities, inventories, 2025)
    assert rolled.total_tco2e == 2_000
    assert len(rolled.duplicates) == 1
    duplicate = rolled.duplicates[0]
    assert duplicate.activity_id == "A"
    assert duplicate.inventory_ids == (1, 2)
    assert rolled.duplicate_tco2e == 1_000


def test_an_entity_outside_its_active_years_is_not_used() -> None:
    entities = [
        FakeEntity(code="OLD", name="Closed", active_to_year=2023),
        FakeEntity(code="NEW", name="Opening", active_from_year=2025),
    ]
    inventories = [
        FakeInventory(
            id=1,
            lines=[_line("A", 1, 1_000_000, "OLD"), _line("B", 1, 2_000_000, "NEW")],
        )
    ]
    rolled = consolidation.consolidate(entities, inventories, 2024)
    assert rolled.by_entity == {}  # neither entity is active in 2024
    assert rolled.unmapped_sites == ("NEW", "OLD")  # sorted, both inactive in 2024


def test_lines_without_a_site_are_kept_visible() -> None:
    rolled = consolidation.consolidate(
        [], [FakeInventory(id=1, lines=[_line("A", 1, 1_000, None)])], 2025
    )
    assert rolled.unmapped_sites == ("(no site)",)
    assert rolled.total_tco2e == 1


def test_a_parent_reports_its_own_activities_plus_everything_below() -> None:
    entities = [
        FakeEntity(code="HOLD", name="Holdings"),
        FakeEntity(code="DE01", name="Berlin", parent_code="HOLD"),
        FakeEntity(code="DE01-PLANT", name="Berlin plant", parent_code="DE01"),
    ]
    inventories = [
        FakeInventory(
            id=1,
            lines=[
                _line("A", 1, 1_000_000, "HOLD"),
                _line("B", 2, 2_000_000, "DE01"),
                _line("C", 3, 500_000, "DE01-PLANT"),
            ],
        )
    ]
    rolled = consolidation.consolidate(entities, inventories, 2025)
    totals = {row.code: (row.own_tco2e, row.subtree_tco2e) for row in rolled.hierarchy}
    assert totals == {"DE01": (2_000, 2_500), "DE01-PLANT": (500, 500), "HOLD": (1_000, 3_500)}
    assert rolled.total_tco2e == 3_500


def test_a_purchase_from_a_group_entity_is_eliminated_from_the_group_total() -> None:
    entities = [
        FakeEntity(code="SUP", name="Green Supplier Ltd"),
        FakeEntity(code="BUY", name="Buyer"),
    ]
    supplier_line = _line("A", 3, 250_000, "BUY", supplier="green supplier ltd")
    inventories = [FakeInventory(id=1, lines=[supplier_line, _line("B", 1, 750_000, "BUY")])]
    rolled = consolidation.consolidate(entities, inventories, 2025)
    assert rolled.total_tco2e == 1_000  # gross: always agrees with the lines
    assert rolled.eliminated_tco2e == 250
    assert rolled.group_tco2e == 750
    assert len(rolled.eliminations) == 1
    elimination = rolled.eliminations[0]
    assert elimination.counterparty_code == "SUP"
    assert elimination.entity_code == "BUY"
    assert elimination.scope == 3


def test_scope_one_and_two_lines_from_a_group_supplier_stay_in_the_total() -> None:
    entities = [
        FakeEntity(code="SUP", name="Green Supplier Ltd"),
        FakeEntity(code="BUY", name="Buyer"),
    ]
    inventories = [
        FakeInventory(
            id=1,
            lines=[
                _line("A", 1, 100_000, "BUY", supplier="Green Supplier Ltd"),
                _line("B", 2, 100_000, "BUY", supplier="Green Supplier Ltd"),
            ],
        )
    ]
    rolled = consolidation.consolidate(entities, inventories, 2025)
    assert rolled.eliminations == ()
    assert rolled.group_tco2e == rolled.total_tco2e == 200


def test_unknown_suppliers_and_self_purchases_are_not_eliminated() -> None:
    entities = [FakeEntity(code="BUY", name="Buyer")]
    inventories = [
        FakeInventory(
            id=1,
            lines=[
                _line("A", 3, 100_000, "BUY", supplier="Someone Else Ltd"),
                _line("B", 3, 100_000, "BUY", supplier="BUY"),
            ],
        )
    ]
    rolled = consolidation.consolidate(entities, inventories, 2025)
    assert rolled.eliminations == ()
    assert rolled.eliminated_tco2e == 0
    assert rolled.group_tco2e == rolled.total_tco2e == 200


def test_an_intercompany_purchase_still_eliminates_when_the_buyer_has_no_entity() -> None:
    entities = [FakeEntity(code="SUP", name="Green Supplier Ltd")]
    inventories = [
        FakeInventory(id=1, lines=[_line("A", 3, 100_000, "", supplier="Green Supplier Ltd")])
    ]
    rolled = consolidation.consolidate(entities, inventories, 2025)
    assert rolled.eliminations[0].entity_code is None
    assert rolled.group_tco2e == 0
