"""Purchased heat is one physical flow, not the sum of two Scope 2 reports."""

from __future__ import annotations

from xml.etree import ElementTree as ET

import pytest
from support_assertions import required_text

from openscope import ActivityRecord, Calculator, EmissionFactor, FactorRegistry, Inventory, Scope
from openscope.accounting.domain.energy import energy_mix as energy_mix
from openscope.infrastructure.serialization.xbrl_xml import NS as NS
from openscope.reporting.application.build_disclosure import build as build
from openscope.reporting.composition import to_xbrl as to_xbrl
from openscope.reporting.domain.models import Period as Period
from openscope.reporting.domain.xbrl_catalog import MAPPINGS as MAPPINGS
from openscope.shared.reporting import Scope2Method


def heat_inventory(rows: list[tuple[str | None, str, Scope2Method, float]]) -> Inventory:
    factors = [
        EmissionFactor(
            factor_id=key,
            name=key,
            activity_unit="kWh",
            co2e_kg=0.2,
            source="Synthetic regression fixture",
            energy_kwh_per_unit=1,
            energy_source=source,
        )
        for key, source in (("heat", "heat"), ("electricity", "electricity"))
    ]
    activities = [
        ActivityRecord(
            activity_id=str(i),
            quantity=mwh * 1000,
            unit="kWh",
            scope=Scope.SCOPE_2,
            scope2_method=method,
            factor_id=source,
            site=site,
        )
        for i, (site, source, method, mwh) in enumerate(rows)
    ]
    return Inventory(Calculator(FactorRegistry(factors)).calculate_many(activities).results)


LB = Scope2Method.LOCATION_BASED
MB = Scope2Method.MARKET_BASED


@pytest.mark.parametrize(
    "rows,heat,electricity",
    [
        ([("A", "heat", LB, 100), ("A", "heat", MB, 100)], 100, 0),
        ([("A", "heat", LB, 100)], 100, 0),
        ([("A", "heat", MB, 100)], 100, 0),
        ([(None, "heat", LB, 100), (None, "heat", MB, 100)], 100, 0),
        ([("A", "heat", LB, 100), ("B", "heat", MB, 50)], 150, 0),
        ([("A", "heat", LB, 40), ("A", "heat", LB, 60), ("A", "heat", MB, 100)], 100, 0),
        # Electricity at the site must not suppress the heat's independent MB-only fallback.
        ([("A", "electricity", LB, 100), ("A", "heat", MB, 50)], 50, 100),
        ([("A", "heat", LB, 100), ("A", "electricity", MB, 50)], 100, 50),
        (
            [
                ("A", "heat", LB, 100),
                ("A", "heat", MB, 100),
                ("A", "electricity", LB, 200),
                ("A", "electricity", MB, 200),
            ],
            100,
            200,
        ),
        # Presence of an LB row, not truthiness of its quantity, selects the physical basis.
        ([("A", "heat", LB, 0), ("A", "heat", MB, 100)], 0, 0),
    ],
)
def test_heat_physical_consumption_is_not_summed_across_methods(
    rows: list[tuple[str | None, str, Scope2Method, float]], heat: float, electricity: float
) -> None:
    m = energy_mix(heat_inventory(rows))
    assert m.heat == pytest.approx(heat)
    assert m.electricity_total == pytest.approx(electricity)
    assert m.total == pytest.approx(heat + electricity)
    assert m.undetermined == pytest.approx(heat + electricity)


def test_dual_heat_disclosure_intensity_and_actual_xbrl_for_all_periods() -> None:
    def period(year: int, amount: float) -> Period:
        return Period(
            heat_inventory([("A", "heat", LB, amount), ("A", "heat", MB, amount)]), year, "AR6"
        )

    d = build(
        period(2026, 100),
        prior=period(2025, 80),
        base=period(2024, 60),
        net_revenue=10_000_000,
        revenue_currency="EUR",
    )
    assert d.ready
    rows = {r.key: r for r in d.rows}
    assert rows["energy_total"].current == 100
    assert rows["energy_total"].prior == 80
    assert rows["energy_total"].base == 60
    assert rows["energy_intensity"].current == 10
    assert rows["energy_undetermined"].current == 100
    # De-duplicating physical heat must not imply its source mix has become known.
    for key in (
        "energy_fossil",
        "energy_nuclear",
        "energy_renewable",
        "energy_renewable_purchased",
        "energy_renewable_share",
    ):
        assert rows[key].current is rows[key].prior is rows[key].base is None
    assert rows["scope2_location"].current == rows["scope2_market"].current == 20
    root = ET.fromstring(to_xbrl(d, "SYNTHETIC", "https://example.org/entities"))
    facts = root.findall("esrs:" + MAPPINGS["energy_total"].concept, NS)
    assert sorted(float(required_text(f)) for f in facts) == [60, 80, 100]


def test_missing_heat_content_still_withholds_totals_instead_of_guessing() -> None:
    inv = heat_inventory([("A", "heat", LB, 100), ("A", "heat", MB, 100)])
    inv = Inventory(
        [
            r.model_copy(update={"energy_kwh": None}) if r.scope2_method == LB else r
            for r in inv.results
        ]
    )
    d = build(Period(inv, 2026, "AR6"), net_revenue=10_000_000)
    rows = {r.key: r for r in d.rows}
    assert rows["energy_total"].current is None
    assert rows["energy_intensity"].current is None
    assert any(c.code == "energy-incomplete" for c in d.checks)


def test_mismatched_dual_heat_boundary_remains_blocking_for_xbrl() -> None:
    inv = heat_inventory([("A", "heat", LB, 100), ("A", "heat", MB, 50)])
    assert energy_mix(inv).total == 100  # Physical selection is not a reconciliation claim.
    d = build(Period(inv, 2026, "AR6"))
    assert not d.ready
    assert any(c.code == "scope2-coverage-gap" for c in d.checks)
    with pytest.raises(ValueError, match="blocking issues"):
        to_xbrl(d, "SYNTHETIC", "https://example.org/entities")
