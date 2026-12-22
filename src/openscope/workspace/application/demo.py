"""Existing idempotent demo/scenario orchestration with explicit file/creation boundaries."""

from collections.abc import Callable
from pathlib import Path

from openscope.accounting.domain.models import ActivityRecord
from openscope.planning.domain.models import Scenario
from openscope.shared.errors import OpenScopeError
from openscope.workspace.application.callbacks import InventoryCreator, RunCreator
from openscope.workspace.application.errors import NotFound
from openscope.workspace.application.ports import DemoStore


def load(
    store: DemoStore,
    *,
    find: Callable[[str], Path | None],
    create_inventory: InventoryCreator,
    create_run: RunCreator,
    read_activities: Callable[[Path], list[ActivityRecord]],
    read_bytes: Callable[[Path], bytes],
) -> dict[str, int]:
    """Run the existing load sequence with explicit consumed dependencies."""
    acts_file = find("uk_demo_activities.csv")
    ledger_file = find("ledger_sample.csv")
    if acts_file is None or ledger_file is None:
        raise OpenScopeError("Demo data is not available on this server")
    demo = {r.reporting_year: r for r in store.inventories()}
    prior_file = find("uk_demo_activities_2024.csv")
    if 2024 not in demo and prior_file is not None:
        demo[2024] = create_inventory(
            name="Demo: UK company 2024 (DESNZ factors)",
            source="demo",
            activities=read_activities(prior_file),
            gwp_set="AR5",
            reporting_year=2024,
            derive_cat3=True,
        )
    if 2025 not in demo:
        demo[2025] = create_inventory(
            name="Demo: UK company 2025 (DESNZ factors)",
            source="demo",
            activities=read_activities(acts_file),
            gwp_set="AR5",
            reporting_year=2025,
            derive_cat3=True,
        )
    inv = demo[2025]
    run = store.run()
    if run is None:
        run = create_run(
            read_bytes(ledger_file),
            name="Demo: AP ledger 2025",
            threshold=0.85,
            use_llm=False,
            currency=None,
            internal=True,
        )
    return dict(inventory_id=inv.id, run_id=run.id)


def scenario(find: Callable[[str], Path | None], read_text: Callable[[Path], str]) -> Scenario:
    """Run the existing scenario sequence with explicit consumed dependencies."""
    path = find("pathway_demo_scenario.json")
    if path is None:
        raise NotFound("No demo scenario on this server")
    return Scenario.model_validate_json(read_text(path))
