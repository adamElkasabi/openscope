"""Climate disclosure tables: ESRS E1-6 and IFRS S2 §29(a) GHG emissions.

What this module does
---------------------
It turns calculated inventories into the GHG emissions table each framework asks for, with
year-on-year and base-year comparison, GHG intensity per net revenue, a readiness check
(issues an assurance provider would raise) and a basis-of-preparation note generated from the
calculation metadata.

References (paragraph numbers, not XBRL element names)
------------------------------------------------------
* **ESRS E1** (Commission Delegated Regulation (EU) 2023/2772, "Set 1"), disclosure requirement
  E1-6 *Gross Scopes 1, 2, 3 and Total GHG emissions*: §44, §48 (Scope 1 and the share from
  regulated emission trading schemes), §49 (Scope 2 location- and market-based), §51 (Scope 3,
  significant categories), §52 (totals), §53-55 (GHG intensity per net revenue).
* **IFRS S2** *Climate-related Disclosures* §29(a): absolute gross Scope 1, 2 and 3 GHG
  emissions measured with the GHG Protocol Corporate Standard; Scope 2 location-based plus
  information on contractual instruments; the Scope 3 categories included.

The EU "Omnibus" simplification and EFRAG's simplified ESRS change parts of ESRS. Check the
version that applies to your reporting period. This module covers the emissions metrics only,
not targets (E1-4), transition plans (E1-1) or removals and credits (E1-7).
"""

from __future__ import annotations

import csv
import io
import json
import math

from openscope.accounting.domain.energy import GridMix
from openscope.reporting.domain.basis import basis_of_preparation as _basis
from openscope.reporting.domain.metrics import inventory_metrics as _metrics
from openscope.reporting.domain.metrics import metric_value as _value
from openscope.reporting.domain.models import Disclosure as Disclosure
from openscope.reporting.domain.models import Framework as Framework
from openscope.reporting.domain.models import Period as Period
from openscope.reporting.domain.models import Row as Row
from openscope.reporting.domain.readiness import _cat3_checks as _cat3_checks
from openscope.reporting.domain.readiness import _edition_changes as _edition_changes
from openscope.reporting.domain.readiness import _editions as _editions
from openscope.reporting.domain.readiness import energy_checks as _energy_checks
from openscope.reporting.domain.readiness import readiness_checks as _checks
from openscope.shared.reporting import Scope3Category
from openscope.shared.validation import Check as Check
from openscope.shared.validation import Level as Level


# -- table assembly ----------------------------------------------------------------------------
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


# -- renderers ---------------------------------------------------------------------------------
SECTION_TITLES = {
    "E1-6": "E1-6 Gross Scopes 1, 2, 3 and total GHG emissions",
    "E1-5": "E1-5 Energy consumption and mix",
    "S2": "IFRS S2 §29(a) Greenhouse gas emissions",
}


def _num(v: float | None, unit: str = "") -> str:
    return "" if v is None else f"{v:,.1f}"


def _pct(v: float | None) -> str:
    return "" if v is None else f"{v:+.1%}"


def to_csv(d: Disclosure) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(
        ["section", "key", "metric", "reference", "unit", f"base year {d.base_year or ''}".strip(),
         f"N-1 {d.prior_year or ''}".strip(), f"N {d.reporting_year or ''}".strip(),
         "% N / N-1", "% N / base year"]
    )  # fmt: skip
    for r in d.rows:
        w.writerow(
            [
                r.section,
                r.key,
                r.label,
                r.reference,
                r.unit,
                "" if r.base is None else round(r.base, 3),
                "" if r.prior is None else round(r.prior, 3),
                "" if r.current is None else round(r.current, 3),
                "" if r.change_vs_prior is None else round(r.change_vs_prior * 100, 2),
                "" if r.change_vs_base is None else round(r.change_vs_base * 100, 2),
            ]
        )
    return buf.getvalue()


def to_markdown(d: Disclosure) -> str:
    n, p, b = d.reporting_year or "N", d.prior_year or "N-1", d.base_year or "Base year"
    lines = [f"# {d.title}"]
    section = None
    for r in d.rows:
        if r.section != section:
            section = r.section
            lines += [
                "",
                f"## {SECTION_TITLES.get(section, section)}",
                "",
                f"| Metric | Reference | Unit | {b} | {p} | {n} | % N / N-1 | % N / base |",
                "|---|---|---|--:|--:|--:|--:|--:|",
            ]
        label = ("&nbsp;&nbsp;&nbsp;&nbsp;" * r.indent) + r.label
        lines.append(
            f"| {label} | {r.reference} | {r.unit} | {_num(r.base, r.unit)} | "
            f"{_num(r.prior, r.unit)} | {_num(r.current, r.unit)} | {_pct(r.change_vs_prior)} | "
            f"{_pct(r.change_vs_base)} |"
        )
    lines += ["", "## Basis of preparation", ""] + [f"- {p}" for p in d.basis]
    lines += ["", "## Readiness checks", ""]
    lines += [f"- **{c.level.value}** ({c.code}): {c.message}" for c in d.checks]
    lines += [
        "",
        "_Generated by openscope. Paragraph references are to ESRS Set 1 (Delegated Regulation "
        "(EU) 2023/2772) and IFRS S2; check the version applicable to your reporting period._",
        "",
    ]
    return "\n".join(lines)


def to_json(d: Disclosure) -> str:
    return json.dumps(d.as_dict(), indent=2)
