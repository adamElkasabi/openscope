from __future__ import annotations

import io
import json
import zipfile
from xml.etree import ElementTree as ET

import pytest

from openscope import Inventory, Scope
from openscope.accounting.domain.energy import GridMix, energy_mix
from openscope.infrastructure.serialization.disclosure import to_csv, to_json, to_markdown
from openscope.infrastructure.serialization.xbrl_validation import (
    validate_instance,
)
from openscope.infrastructure.serialization.xbrl_xml import NS
from openscope.reporting.application.build_disclosure import build
from openscope.reporting.composition import export_bundle, to_xbrl
from openscope.reporting.domain.models import Period
from openscope.reporting.domain.xbrl_catalog import MAPPINGS
from openscope.reporting.domain.xbrl_coverage import tagging_report
from tests.support.builders.energy_completeness.constants import SOURCE_TOTALS
from tests.support.builders.energy_completeness.inventory import inventory
from tests.support.contracts.assertions import required_element, required_text


@pytest.mark.parametrize("same_site", [False, True])
def test_some_mix_evidence_is_not_complete_coverage(same_site: bool) -> None:
    m = energy_mix(inventory("partial", same_site))
    assert m.mix_basis and sum(m.mix_basis.values()) == pytest.approx(500)
    assert m.electricity_undetermined == pytest.approx(500)
    assert m.renewable_known == m.renewable_purchased_known == pytest.approx(150)
    assert m.fossil is m.nuclear is m.renewable is m.renewable_purchased is None
    d = build(Period(inventory("partial", same_site), 2026, "AR6"))
    rows = {r.key: r for r in d.rows}
    assert all(rows[k].current is None for k in SOURCE_TOTALS)
    assert rows["energy_total"].current == pytest.approx(3000)
    assert rows["energy_fossil_fuels"].current == pytest.approx(2000)
    # Diagnostic raw components are not substituted into complete source facts.
    assert rows["energy_undetermined"].current == pytest.approx(500)


@pytest.mark.parametrize(
    "mode,code",
    [
        ("unknown", "energy-mix"),
        ("partial", "energy-mix"),
        ("heat", "energy-heat-mix"),
        ("missing", "energy-incomplete"),
    ],
)
@pytest.mark.parametrize("affected", ["current", "prior", "base"])
def test_incomplete_period_omitted_from_xml_and_bundle_but_other_periods_survive(
    mode: str, code: str, affected: str
) -> None:
    periods = {
        label: Period(inventory(mode if label == affected else "complete"), year, "AR6")
        for label, year in (("current", 2026), ("prior", 2025), ("base", 2024))
    }
    d = build(
        periods["current"],
        prior=periods["prior"],
        base=periods["base"],
        net_revenue=10_000_000,
        revenue_currency="EUR",
    )
    assert d.ready  # Omit unsafe facts, rather than blocking unrelated GHG facts.
    rows = {r.key: r for r in d.rows}
    withheld = set(SOURCE_TOTALS)
    if mode == "missing":
        withheld |= {"energy_total", "energy_fossil_fuels", "energy_renewable_fuels"}
        if affected == "current":
            assert rows["energy_intensity"].current is None
    else:
        assert getattr(rows["energy_total"], affected) == pytest.approx(
            3100 if mode == "heat" else 3000
        )
    assert all(getattr(rows[k], affected) is None for k in withheld)
    assert any(
        c.code == code and str(periods[affected].year) in c.message and "withheld" in c.message
        for c in d.checks
    )
    coverage = {r["key"]: r for r in tagging_report(d)["mapped"]}
    for key in withheld:
        if key in coverage:
            assert affected not in coverage[key]["populated_periods"]
    xml = to_xbrl(d, "test-entity", "https://example.org/entities")
    assert validate_instance(xml) == []
    root = ET.fromstring(xml)
    for key in withheld:
        if key not in MAPPINGS:
            continue
        facts = root.findall("esrs:" + MAPPINGS[key].concept, NS)
        assert not any(f.attrib["contextRef"].split("-")[0] == affected for f in facts)
        assert len(facts) == 2  # Complete comparative periods are not lost.
    assert len(root.findall("esrs:" + MAPPINGS["scope1"].concept, NS)) == 3
    archive = zipfile.ZipFile(
        io.BytesIO(export_bundle(d, "test-entity", "https://example.org/entities"))
    )
    assert archive.read("instance.xbrl").decode() == xml
    source = json.loads(archive.read("source-disclosure.json"))
    assert all(r[affected] is None for r in source["rows"] if r["key"] in withheld)
    # All human-readable formats use the same withheld values (no alternate calculation).
    assert json.loads(to_json(d))["rows"] == source["rows"]
    assert "energy_renewable" in to_csv(d) and "Energy" in to_markdown(d)


def test_complete_mix_restores_totals_share_and_true_zero() -> None:
    d = build(Period(inventory("partial"), 2026, "AR6"), grid_mix=GridMix(0.6, 0.1, 0.3))
    rows = {r.key: r for r in d.rows}
    assert rows["energy_fossil"].current == pytest.approx(2600)
    assert rows["energy_nuclear"].current == pytest.approx(100)
    assert rows["energy_renewable"].current == pytest.approx(300)
    assert rows["energy_renewable_share"].current == pytest.approx(10)
    components: list[float] = []
    for key in ("energy_fossil", "energy_nuclear", "energy_renewable"):
        value = rows[key].current
        assert value is not None
        components.append(value)
    assert sum(components) == rows["energy_total"].current
    assert not any(c.code == "energy-mix" for c in d.checks)
    root = ET.fromstring(to_xbrl(d, "test-entity", "https://example.org/entities"))
    assert (
        required_text(
            required_element(root, "esrs:" + MAPPINGS["energy_renewable_fuels"].concept, NS)
        )
        == "0.000"
    )


def test_even_sub_rounding_unknown_energy_withholds_totals() -> None:
    inv = inventory("partial")
    inv = Inventory(
        [
            r.model_copy(update={"energy_kwh": 0.1}) if r.activity_id == "two" else r
            for r in inv.results
        ]
    )
    m = energy_mix(inv)
    assert m.electricity_undetermined == pytest.approx(0.0001)
    assert m.fossil is m.renewable is None
    d = build(Period(inv, 2026, "AR6"))
    assert any(c.code == "energy-mix" for c in d.checks)


def test_fully_certified_electricity_needs_no_residual_mix_and_preserves_zero_facts() -> None:
    from openscope.shared.reporting import EnergySource, Scope2Method

    inv = inventory("unknown")
    inv = Inventory(
        [
            r.model_copy(
                update={
                    "energy_source": EnergySource.RENEWABLE_ELECTRICITY,
                    "scope2_method": Scope2Method.MARKET_BASED,
                }
            )
            if r.scope == Scope.SCOPE_2
            else r
            for r in inv.results
        ]
    )
    m = energy_mix(inv)
    assert not m.mix_basis
    assert m.electricity_other == m.undetermined == m.nuclear == 0
    assert m.renewable == m.renewable_purchased == pytest.approx(1000)
    assert m.fossil == pytest.approx(2000)
    d = build(Period(inv, 2026, "AR6"))
    rows = {r.key: r for r in d.rows}
    assert rows["energy_renewable_share"].current == pytest.approx(100 / 3)
    root = ET.fromstring(to_xbrl(d, "test-entity", "https://example.org/entities"))
    assert (
        required_text(required_element(root, "esrs:" + MAPPINGS["energy_nuclear"].concept, NS))
        == "0.000"
    )
