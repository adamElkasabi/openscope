"""Build the existing disclosure report without rendering, files or HTTP/ORM adapters."""

from __future__ import annotations

import math

from openscope.accounting.domain.energy import GridMix
from openscope.reporting.domain.basis import basis_of_preparation as _basis
from openscope.reporting.domain.metrics import inventory_metrics as _metrics
from openscope.reporting.domain.metrics import metric_value as _value
from openscope.reporting.domain.models import Disclosure, Framework, Period, Row
from openscope.reporting.domain.readiness import energy_checks as _energy_checks
from openscope.reporting.domain.readiness import readiness_checks as _checks
from openscope.shared.reporting import Scope3Category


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
    fw = Framework(framework)
    cur = _metrics(current.inventory, net_revenue, grid_mix)
    pri = _metrics(prior.inventory, None, grid_mix) if prior else None
    bas = _metrics(base.inventory, None, grid_mix) if base else None

    def row(
        key: str,
        label: str,
        ref: str,
        unit: str = "tCO2e",
        indent: int = 0,
        section: str = "E1-6",
    ) -> Row:
        return Row(key, label, ref, unit, _value(cur, key), _value(pri, key), _value(bas, key),
                   indent, section=section)  # fmt: skip

    rows: list[Row] = []
    if fw == Framework.ESRS:
        rows += [
            row("scope1", "Gross Scope 1 GHG emissions", "E1-6 §48(a)"),
            Row(
                "scope1_ets",
                "Percentage of Scope 1 from regulated emission trading schemes",
                "E1-6 §48(b)",
                "%",
                ets_share * 100 if ets_share is not None else None,
                indent=1,
            ),  # fmt: skip
            row("scope2_location", "Gross location-based Scope 2 GHG emissions", "E1-6 §49(a)"),
            row("scope2_market", "Gross market-based Scope 2 GHG emissions", "E1-6 §49(b)"),
            row("scope3", "Total gross indirect (Scope 3) GHG emissions", "E1-6 §51"),
        ]
    else:
        rows += [
            row("scope1", "Absolute gross Scope 1 GHG emissions", "IFRS S2 §29(a)(i)(1)"),
            row(
                "scope2_location",
                "Absolute gross Scope 2 GHG emissions (location-based)",
                "IFRS S2 §29(a)(i)(2), §29(a)(v)",
            ),  # fmt: skip
            row(
                "scope2_market",
                "Scope 2 GHG emissions (market-based, contractual instruments)",
                "IFRS S2 §29(a)(v)",
            ),  # fmt: skip
            row("scope3", "Absolute gross Scope 3 GHG emissions", "IFRS S2 §29(a)(i)(3)"),
        ]
    cats = sorted(
        {int(c) for c in current.inventory.scope3_by_category_t()}
        | ({int(k.rsplit("_", 1)[1]) for k in pri if k.startswith("scope3_cat_")} if pri else set())
        | ({int(k.rsplit("_", 1)[1]) for k in bas if k.startswith("scope3_cat_")} if bas else set())
    )
    cat_ref = "E1-6 §51, AR 46" if fw == Framework.ESRS else "IFRS S2 §29(a)(vi)"
    for c in cats:
        rows.append(row(f"scope3_cat_{c}", f"{c}. {Scope3Category(c).label}", cat_ref, indent=1))
    if fw == Framework.ESRS:
        rows += [
            row("total_location", "Total GHG emissions (location-based)", "E1-6 §52(a)"),
            row("total_market", "Total GHG emissions (market-based)", "E1-6 §52(b)"),
        ]
        unit = f"tCO2e per million {revenue_currency or 'currency units'} net revenue"
        rows += [
            Row(
                "intensity_location",
                "GHG intensity per net revenue (location-based)",
                "E1-6 §53",
                unit,
                cur.get("intensity_location"),
            ),  # fmt: skip
            Row(
                "intensity_market",
                "GHG intensity per net revenue (market-based)",
                "E1-6 §53",
                unit,
                cur.get("intensity_market"),
            ),  # fmt: skip
        ]
        rows += [
            Row(
                "biogenic",
                "Biogenic CO2 emissions (outside the scopes)",
                "E1-6 AR 43, 45, 46",
                "tCO2",
                sum(v or 0 for k, v in cur.items() if k.startswith("biogenic_")),
                None
                if pri is None
                else sum(v or 0 for k, v in pri.items() if k.startswith("biogenic_")),
                None
                if bas is None
                else sum(v or 0 for k, v in bas.items() if k.startswith("biogenic_")),
            ),  # fmt: skip
            row(
                "biogenic_scope1",
                "from Scope 1 sources (e.g. biofuel blends)",
                "E1-6 AR 43",
                "tCO2",
                indent=1,
            ),  # fmt: skip
            row(
                "biogenic_scope2",
                "from purchased electricity (location-based)",
                "E1-6 AR 45",
                "tCO2",
                indent=1,
            ),  # fmt: skip
            row("biogenic_scope3", "from Scope 3 sources", "E1-6 AR 46", "tCO2", indent=1),
        ]
        e = "E1-5"
        rows += [
            row(
                "energy_fossil", "Total fossil energy consumption", "E1-5 §37(a)", "MWh", section=e
            ),  # fmt: skip
            row(
                "energy_fossil_fuels",
                "of which fossil fuels (own combustion)",
                "E1-5 §37(a)",
                "MWh",
                indent=1,
                section=e,
            ),
            row(
                "energy_nuclear",
                "Consumption from nuclear sources",
                "E1-5 §37(b)",
                "MWh",
                section=e,
            ),  # fmt: skip
            row(
                "energy_renewable",
                "Total renewable energy consumption",
                "E1-5 §37(c)",
                "MWh",
                section=e,
            ),  # fmt: skip
            row(
                "energy_renewable_fuels",
                "Fuel consumption from renewable sources, incl. biomass",
                "E1-5 §37(c)(i)",
                "MWh",
                indent=1,
                section=e,
            ),  # fmt: skip
            row(
                "energy_renewable_purchased",
                "Purchased electricity, heat, steam and cooling from renewable sources",
                "E1-5 §37(c)(ii)",
                "MWh",
                indent=1,
                section=e,
            ),  # fmt: skip
            row(
                "energy_self_generated",
                "Self-generated non-fuel renewable energy",
                "E1-5 §37(c)(iii)",
                "MWh",
                indent=1,
                section=e,
            ),  # fmt: skip
        ]
        if (cur.get("energy_undetermined") or 0) > 0:
            rows.append(
                row(
                    "energy_undetermined",
                    "Purchased energy with undetermined source mix",
                    "see readiness checks",
                    "MWh",
                    section=e,
                )  # fmt: skip
            )
        revenue_unit = f"MWh per million {revenue_currency or 'currency units'} net revenue"
        rows += [
            row("energy_total", "Total energy consumption", "E1-5 §37, AR 34", "MWh", section=e),
            row(
                "energy_renewable_share",
                "Share of renewable sources in total energy consumption",
                "E1-5 AR 34",
                "%",
                section=e,
            ),  # fmt: skip
            Row(
                "energy_intensity",
                "Energy intensity per net revenue (high climate impact sectors)",
                "E1-5 §40",
                revenue_unit,
                cur.get("energy_intensity"),
                section=e,
            ),  # fmt: skip
        ]
    else:
        rows.append(
            row("total_location", "Total Scope 1, 2 (location-based) and 3", "IFRS S2 §29(a)(i)")
        )

    if fw == Framework.ISSB:
        for r in rows:
            r.section = "S2"
    title = (
        "ESRS E1 Climate change: GHG emissions (E1-6) and energy (E1-5)"
        if fw == Framework.ESRS
        else "IFRS S2 §29(a) Greenhouse gas emissions"
    )
    return Disclosure(
        framework=fw,
        title=title,
        reporting_year=current.year,
        prior_year=prior.year if prior else None,
        base_year=base.year if base else None,
        rows=rows,
        checks=_checks(
            fw,
            current,
            errors=calculation_errors,
            net_revenue=net_revenue,
            ets_share=ets_share,
            prior=prior,
            grid_mix=grid_mix,
        )
        + (
            [c for p in (prior, base) if p is not None for c in _energy_checks(p, grid_mix)]
            if fw == Framework.ESRS
            else []
        ),
        basis=_basis(current, fw, period_grid=grid_mix is not None),
        revenue_currency=revenue_currency,
    )
