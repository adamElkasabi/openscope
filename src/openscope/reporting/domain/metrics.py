"""Disclosure metrics from calculated inventories, preserving aggregation order.

No validation/readiness, framework table policy, or rendering belongs here.
"""

from __future__ import annotations

from openscope.accounting.domain.energy import GridMix, biogenic_t, energy_mix
from openscope.accounting.domain.inventory import Inventory
from openscope.shared.reporting import Scope, Scope2Method


def inventory_metrics(
    inv: Inventory, net_revenue: float | None, grid_mix: GridMix | None = None
) -> dict[str, float | None]:
    """Compute scope, biogenic, energy and optional revenue-intensity metrics."""
    s1 = inv.scope1_t()
    s2l = inv.scope2_t(Scope2Method.LOCATION_BASED)
    s2m = inv.scope2_t(Scope2Method.MARKET_BASED)
    s3 = inv.scope3_t()
    total_l, total_m = s1 + s2l + s3, s1 + s2m + s3
    out: dict[str, float | None] = {
        "scope1": s1,
        "scope2_location": s2l,
        "scope2_market": s2m,
        "scope3": s3,
        "total_location": total_l,
        "total_market": total_m,
        "biogenic_scope1": biogenic_t(inv, Scope.SCOPE_1),
        "biogenic_scope2": biogenic_t(inv, Scope.SCOPE_2),
        "biogenic_scope3": biogenic_t(inv, Scope.SCOPE_3),
    }
    for cat, v in inv.scope3_by_category_t().items():
        out[f"scope3_cat_{int(cat)}"] = v
    m = energy_mix(inv, grid_mix)
    out |= {
        "energy_fossil": m.fossil,
        "energy_fossil_fuels": m.fossil_fuels,
        "energy_nuclear": m.nuclear,
        "energy_renewable": m.renewable,
        "energy_renewable_fuels": m.renewable_fuels,
        "energy_renewable_purchased": m.renewable_purchased,
        "energy_self_generated": None,
        "energy_undetermined": m.undetermined,
        "energy_total": m.total,
        "energy_renewable_share": (
            m.renewable / m.total * 100 if m.total and m.renewable is not None else None
        ),
    }
    if net_revenue:
        # per million currency units, for readability
        out["intensity_location"] = total_l / net_revenue * 1e6
        out["intensity_market"] = total_m / net_revenue * 1e6
        out["energy_intensity"] = m.total / net_revenue * 1e6
    if m.lines_without_energy:
        # Unknown quantities can affect any source component and the denominator.
        # Keep only the explicitly labelled known undetermined-MWh diagnostic.
        for key in out:
            if key.startswith("energy_") and key != "energy_undetermined":
                out[key] = None
    return out


def metric_value(metrics: dict[str, float | None] | None, key: str) -> float | None:
    """Read a metric, treating absent Scope 3 categories as zero only."""
    if metrics is None:
        return None
    return metrics.get(key, 0.0 if key.startswith("scope3_cat_") else None)
