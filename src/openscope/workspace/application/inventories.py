"""Inventory calculation/stage/commit and upload/prune orchestration, without ORM/HTTP."""

from collections.abc import Callable, Sequence

from openscope.accounting.domain.calculator import BatchResult, Calculator
from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import ActivityRecord
from openscope.factors.domain.registry import FactorRegistry
from openscope.workspace.application.callbacks import InventoryCreator
from openscope.workspace.application.errors import NotFound
from openscope.workspace.application.ports import Analytics, InventoryRow, InventoryStore


def create(
    store: InventoryStore,
    registry: FactorRegistry,
    analytics: Callable[[Inventory, BatchResult], Analytics],
    *,
    name: str,
    source: str,
    activities: Sequence[ActivityRecord],
    gwp_set: str,
    reporting_year: int | None,
    derive_cat3: bool = False,
) -> InventoryRow:
    """Run the existing create sequence with explicit consumed dependencies."""
    calc = Calculator(
        registry, gwp_set=gwp_set, reporting_year=reporting_year, derive_cat3=derive_cat3
    )
    batch = calc.calculate_many(activities)
    analytics_value = analytics(Inventory(batch.results), batch)
    acts = batch.activities(activities)
    descriptions = {k: a.description for k, a in acts.items()}
    for h in analytics_value.hotspots:
        h.description = descriptions.get(h.activity_id, "")
    row = store.stage(
        name=name,
        source=source,
        gwp_set=gwp_set,
        reporting_year=reporting_year,
        summary=analytics_value.model_dump(mode="json"),
        errors=[e.model_dump() for e in analytics_value.errors],
        results=batch.results,
        activities=acts,
    )
    store.commit()
    return row


def from_csv(
    content: bytes,
    *,
    read: Callable[[bytes], list[ActivityRecord]],
    create_inventory: InventoryCreator,
    prune: Callable[[], None],
    name: str,
    gwp_set: str,
    reporting_year: int | None,
    derive_cat3: bool = False,
) -> InventoryRow:
    """Run the existing from csv sequence with explicit consumed dependencies."""
    activities = read(content)
    row = create_inventory(
        name=name,
        source="upload",
        activities=activities,
        gwp_set=gwp_set,
        reporting_year=reporting_year,
        derive_cat3=derive_cat3,
    )
    prune()
    return row


def lookup(store: InventoryStore, inventory_id: int) -> InventoryRow:
    """Run the existing lookup sequence with explicit consumed dependencies."""
    row = store.get(inventory_id)
    if row is None:
        raise NotFound(f"Inventory {inventory_id} not found")
    return row


def delete(
    store: InventoryStore, inventory_id: int, *, lookup: Callable[[int], InventoryRow]
) -> None:
    """Keep tenant-visible lookup, cascade staging and explicit commit in order."""
    store.delete(lookup(inventory_id))
    store.commit()
