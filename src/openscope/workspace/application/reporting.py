"""Reporting/pathway orchestration over persisted evidence views, not transport/ORM types."""

from collections.abc import Callable

from openscope.accounting.domain.energy import GridMix
from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import EmissionResult
from openscope.planning.domain.models import PathwayResult, Scenario
from openscope.planning.domain.pathways import run as run_pathway
from openscope.reporting.application import build_disclosure as disclosure
from openscope.reporting.domain.models import Disclosure, Period
from openscope.workspace.application.ports import InventoryRow


def period(row: InventoryRow) -> Period:
    """Run the existing period sequence with explicit consumed dependencies."""
    results = [EmissionResult.model_validate(r.result) for r in row.lines]
    return Period(Inventory(results), row.reporting_year, row.gwp_set)


def pathway(row: InventoryRow, scenario: Scenario) -> tuple[Inventory, PathwayResult]:
    """Run the existing pathway sequence with explicit consumed dependencies."""
    results = [EmissionResult.model_validate(r.result) for r in row.lines]
    descriptions = {r.activity_id: r.activity.get("description") or "" for r in row.lines}
    inventory = Inventory(results)
    return (inventory, run_pathway(inventory, scenario, descriptions))


def build(
    row: InventoryRow,
    *,
    lookup: Callable[[int], InventoryRow],
    period_for: Callable[[InventoryRow], Period],
    framework: str,
    prior_id: int | None = None,
    base_id: int | None = None,
    net_revenue: float | None = None,
    revenue_currency: str | None = None,
    ets_share: float | None = None,
    grid_mix: GridMix | None = None,
) -> Disclosure:
    """Run the existing build sequence with explicit consumed dependencies."""
    prior = period_for(lookup(prior_id)) if prior_id else None
    base = period_for(lookup(base_id)) if base_id else None
    return disclosure.build(
        period_for(row),
        framework=framework,
        prior=prior,
        base=base,
        net_revenue=net_revenue,
        revenue_currency=revenue_currency,
        ets_share=ets_share,
        calculation_errors=len(row.errors),
        grid_mix=grid_mix,
    )
