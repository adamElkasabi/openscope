"""Framework table layout: edit rows here without changing report workflow or metrics.

Helpers follow the actual table sections, not a generic schema/rendering framework.
Every call returns fresh mutable Row objects; the supplied metric dictionaries are
read-only inputs by convention and retain their existing insertion/rounding order.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from openscope.reporting.domain.metrics import metric_value
from openscope.reporting.domain.models import Framework, Row
from openscope.shared.reporting import Scope3Category


@dataclass
class TableValues:
    """The three metric dictionaries used while assembling a single report table."""

    current: dict[str, float | None]
    prior: dict[str, float | None] | None
    base: dict[str, float | None] | None

    def row(
        self,
        key: str,
        label: str,
        reference: str,
        unit: str = "tCO2e",
        indent: int = 0,
        section: str = "E1-6",
    ) -> Row:
        """Project one metric into a fresh row without changing absent-category semantics."""
        return Row(
            key,
            label,
            reference,
            unit,
            metric_value(self.current, key),
            metric_value(self.prior, key),
            metric_value(self.base, key),
            indent,
            section=section,
        )


def _scope_rows(framework: Framework, values: TableValues, ets_share: float | None) -> list[Row]:
    """Build the framework-specific headline scope rows."""
    row = values.row
    rows: list[Row] = []
    if framework == Framework.ESRS:
        rows += [
            row("scope1", "Gross Scope 1 GHG emissions", "E1-6 §48(a)"),
            Row(
                "scope1_ets",
                "Percentage of Scope 1 from regulated emission trading schemes",
                "E1-6 §48(b)",
                "%",
                ets_share * 100 if ets_share is not None else None,
                indent=1,
            ),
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
            ),
            row(
                "scope2_market",
                "Scope 2 GHG emissions (market-based, contractual instruments)",
                "IFRS S2 §29(a)(v)",
            ),
            row("scope3", "Absolute gross Scope 3 GHG emissions", "IFRS S2 §29(a)(i)(3)"),
        ]
    return rows


def _category_rows(
    framework: Framework, values: TableValues, current_categories: Iterable[Scope3Category]
) -> list[Row]:
    """Include the ordered category union across current, prior and base periods."""
    row = values.row
    rows: list[Row] = []
    categories = sorted(
        {int(category) for category in current_categories}
        | (
            {int(key.rsplit("_", 1)[1]) for key in values.prior if key.startswith("scope3_cat_")}
            if values.prior
            else set()
        )
        | (
            {int(key.rsplit("_", 1)[1]) for key in values.base if key.startswith("scope3_cat_")}
            if values.base
            else set()
        )
    )
    category_reference = "E1-6 §51, AR 46" if framework == Framework.ESRS else "IFRS S2 §29(a)(vi)"
    for category in categories:
        rows.append(
            row(
                f"scope3_cat_{category}",
                f"{category}. {Scope3Category(category).label}",
                category_reference,
                indent=1,
            )
        )
    return rows


def _emissions_rows(values: TableValues, revenue_currency: str | None) -> list[Row]:
    """Build ESRS totals, revenue intensities and outside-scope biogenic rows."""
    row = values.row
    rows: list[Row] = []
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
            values.current.get("intensity_location"),
        ),
        Row(
            "intensity_market",
            "GHG intensity per net revenue (market-based)",
            "E1-6 §53",
            unit,
            values.current.get("intensity_market"),
        ),
    ]
    rows += [
        Row(
            "biogenic",
            "Biogenic CO2 emissions (outside the scopes)",
            "E1-6 AR 43, 45, 46",
            "tCO2",
            sum(v or 0 for key, v in values.current.items() if key.startswith("biogenic_")),
            None
            if values.prior is None
            else sum(v or 0 for key, v in values.prior.items() if key.startswith("biogenic_")),
            None
            if values.base is None
            else sum(v or 0 for key, v in values.base.items() if key.startswith("biogenic_")),
        ),
        row(
            "biogenic_scope1",
            "from Scope 1 sources (e.g. biofuel blends)",
            "E1-6 AR 43",
            "tCO2",
            indent=1,
        ),
        row(
            "biogenic_scope2",
            "from purchased electricity (location-based)",
            "E1-6 AR 45",
            "tCO2",
            indent=1,
        ),
        row("biogenic_scope3", "from Scope 3 sources", "E1-6 AR 46", "tCO2", indent=1),
    ]
    return rows


def _energy_rows(values: TableValues, revenue_currency: str | None) -> list[Row]:
    """Build ESRS energy rows, retaining diagnostic-only undetermined quantities."""
    row = values.row
    rows: list[Row] = []
    energy_section = "E1-5"
    rows += [
        row(
            "energy_fossil",
            "Total fossil energy consumption",
            "E1-5 §37(a)",
            "MWh",
            section=energy_section,
        ),
        row(
            "energy_fossil_fuels",
            "of which fossil fuels (own combustion)",
            "E1-5 §37(a)",
            "MWh",
            indent=1,
            section=energy_section,
        ),
        row(
            "energy_nuclear",
            "Consumption from nuclear sources",
            "E1-5 §37(b)",
            "MWh",
            section=energy_section,
        ),
        row(
            "energy_renewable",
            "Total renewable energy consumption",
            "E1-5 §37(c)",
            "MWh",
            section=energy_section,
        ),
        row(
            "energy_renewable_fuels",
            "Fuel consumption from renewable sources, incl. biomass",
            "E1-5 §37(c)(i)",
            "MWh",
            indent=1,
            section=energy_section,
        ),
        row(
            "energy_renewable_purchased",
            "Purchased electricity, heat, steam and cooling from renewable sources",
            "E1-5 §37(c)(ii)",
            "MWh",
            indent=1,
            section=energy_section,
        ),
        row(
            "energy_self_generated",
            "Self-generated non-fuel renewable energy",
            "E1-5 §37(c)(iii)",
            "MWh",
            indent=1,
            section=energy_section,
        ),
    ]
    if (values.current.get("energy_undetermined") or 0) > 0:
        rows.append(
            row(
                "energy_undetermined",
                "Purchased energy with undetermined source mix",
                "see readiness checks",
                "MWh",
                section=energy_section,
            )
        )
    revenue_unit = f"MWh per million {revenue_currency or 'currency units'} net revenue"
    rows += [
        row(
            "energy_total",
            "Total energy consumption",
            "E1-5 §37, AR 34",
            "MWh",
            section=energy_section,
        ),
        row(
            "energy_renewable_share",
            "Share of renewable sources in total energy consumption",
            "E1-5 AR 34",
            "%",
            section=energy_section,
        ),
        Row(
            "energy_intensity",
            "Energy intensity per net revenue (high climate impact sectors)",
            "E1-5 §40",
            revenue_unit,
            values.current.get("energy_intensity"),
            section=energy_section,
        ),
    ]
    return rows


def build_table(
    framework: Framework,
    values: TableValues,
    current_categories: Iterable[Scope3Category],
    *,
    ets_share: float | None,
    revenue_currency: str | None,
) -> tuple[str, list[Row]]:
    """Return the existing title and ordered fresh rows for the selected framework."""
    rows = _scope_rows(framework, values, ets_share)
    rows.extend(_category_rows(framework, values, current_categories))
    if framework == Framework.ESRS:
        rows.extend(_emissions_rows(values, revenue_currency))
        rows.extend(_energy_rows(values, revenue_currency))
    else:
        rows.append(
            values.row(
                "total_location", "Total Scope 1, 2 (location-based) and 3", "IFRS S2 §29(a)(i)"
            )
        )
    if framework == Framework.ISSB:
        for row in rows:
            row.section = "S2"
    title = (
        "ESRS E1 Climate change: GHG emissions (E1-6) and energy (E1-5)"
        if framework == Framework.ESRS
        else "IFRS S2 §29(a) Greenhouse gas emissions"
    )
    return title, rows
