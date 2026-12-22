"""Build the existing disclosure report without rendering, files or HTTP/ORM adapters."""

from __future__ import annotations

import math

from openscope.accounting.domain.energy import GridMix
from openscope.reporting.domain.basis import basis_of_preparation
from openscope.reporting.domain.metrics import inventory_metrics
from openscope.reporting.domain.models import Disclosure, Framework, Period
from openscope.reporting.domain.readiness import energy_checks, readiness_checks
from openscope.reporting.domain.tables import TableValues, build_table


def build(
    current: Period,
    *,
    framework: Framework | str = Framework.ESRS,
    prior: Period | None = None,
    base: Period | None = None,
    net_revenue: float | None = None,
    revenue_currency: str | None = None,
    ets_share: float | None = None,
    calculation_errors: int = 0,
    grid_mix: GridMix | None = None,
) -> Disclosure:
    """Assemble the existing ESRS/ISSB table, checks and basis from supplied periods."""
    if net_revenue is not None and (not math.isfinite(net_revenue) or net_revenue <= 0):
        raise ValueError("Net revenue must be finite and positive")
    if ets_share is not None and (not math.isfinite(ets_share) or not 0 <= ets_share <= 1):
        raise ValueError("ETS share must be finite and between zero and one")
    selected_framework = Framework(framework)
    current_metrics = inventory_metrics(current.inventory, net_revenue, grid_mix)
    prior_metrics = inventory_metrics(prior.inventory, None, grid_mix) if prior else None
    base_metrics = inventory_metrics(base.inventory, None, grid_mix) if base else None

    title, rows = build_table(
        selected_framework,
        TableValues(current_metrics, prior_metrics, base_metrics),
        current.inventory.scope3_by_category_t(),
        ets_share=ets_share,
        revenue_currency=revenue_currency,
    )
    return Disclosure(
        framework=selected_framework,
        title=title,
        reporting_year=current.year,
        prior_year=prior.year if prior else None,
        base_year=base.year if base else None,
        rows=rows,
        checks=readiness_checks(
            selected_framework,
            current,
            errors=calculation_errors,
            net_revenue=net_revenue,
            ets_share=ets_share,
            prior=prior,
            grid_mix=grid_mix,
        )
        + (
            [c for p in (prior, base) if p is not None for c in energy_checks(p, grid_mix)]
            if selected_framework == Framework.ESRS
            else []
        ),
        basis=basis_of_preparation(current, selected_framework, period_grid=grid_mix is not None),
        revenue_currency=revenue_currency,
    )
