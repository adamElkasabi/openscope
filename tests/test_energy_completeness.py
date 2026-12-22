"""Coverage boundaries must survive disclosure, comparative periods and actual XBRL bytes."""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient
from support_assertions import required_element, required_text

from openscope import ActivityRecord, Calculator, EmissionFactor, FactorRegistry, Inventory, Scope
from openscope.accounting.domain.energy import GridMix as GridMix
from openscope.accounting.domain.energy import energy_mix as energy_mix
from openscope.infrastructure.serialization.disclosure import to_csv as to_csv
from openscope.infrastructure.serialization.disclosure import to_json as to_json
from openscope.infrastructure.serialization.disclosure import to_markdown as to_markdown
from openscope.infrastructure.serialization.xbrl_validation import (
    validate_instance as validate_instance,
)
from openscope.infrastructure.serialization.xbrl_xml import NS as NS
from openscope.reporting.application.build_disclosure import build as build
from openscope.reporting.composition import export_bundle as export_bundle
from openscope.reporting.composition import to_xbrl as to_xbrl
from openscope.reporting.domain.models import Period as Period
from openscope.reporting.domain.xbrl_catalog import MAPPINGS as MAPPINGS
from openscope.reporting.domain.xbrl_coverage import tagging_report as tagging_report

SOURCE_TOTALS = (
    "energy_fossil",
    "energy_nuclear",
    "energy_renewable",
    "energy_renewable_purchased",
    "energy_renewable_share",
)


def inventory(mode: str = "complete", same_site: bool = False) -> Inventory:
    factors = [
        EmissionFactor(
            factor_id="known",
            name="known electricity",
            activity_unit="kWh",
            co2e_kg=0.2,
            source="test measured factor",
            energy_kwh_per_unit=1,
            energy_source="electricity",
            fossil_share=0.6,
            nuclear_share=0.1,
            renewable_share=0.3,
        ),
        EmissionFactor(
            factor_id="unknown",
            name="unclassified electricity",
            activity_unit="kWh",
            co2e_kg=0.2,
            source="test measured factor",
            energy_kwh_per_unit=1,
            energy_source="electricity",
        ),
        EmissionFactor(
            factor_id="fuel",
            name="fuel",
            activity_unit="kWh",
            co2e_kg=0.1,
            source="test measured factor",
            energy_kwh_per_unit=1,
            energy_source="fossil_fuel",
        ),
        EmissionFactor(
            factor_id="heat",
            name="heat",
            activity_unit="kWh",
            co2e_kg=0.1,
            source="test measured factor",
            energy_kwh_per_unit=1,
            energy_source="heat",
        ),
    ]
    activities = [
        ActivityRecord(
            activity_id="one",
            quantity=500_000,
            unit="kWh",
            scope=Scope.SCOPE_2,
            factor_id="unknown" if mode == "unknown" else "known",
            site="one",
        ),
        ActivityRecord(
            activity_id="two",
            quantity=500_000,
            unit="kWh",
            scope=Scope.SCOPE_2,
            factor_id="unknown" if mode in {"unknown", "partial"} else "known",
            site="one" if same_site else "two",
        ),
        ActivityRecord(
            activity_id="fuel",
            quantity=2_000_000,
            unit="kWh",
            scope=Scope.SCOPE_1,
            factor_id="fuel",
        ),
    ]
    if mode == "heat":
        activities.append(
            ActivityRecord(
                activity_id="heat",
                quantity=100_000,
                unit="kWh",
                scope=Scope.SCOPE_2,
                factor_id="heat",
                site="heat",
            )
        )
    results = Calculator(FactorRegistry(factors)).calculate_many(activities).results
    if mode == "missing":
        results = [
            r.model_copy(update={"energy_kwh": None}) if r.activity_id == "fuel" else r
            for r in results
        ]
    return Inventory(results)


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


def test_http_disclosure_tagging_xml_and_bundle_apply_same_coverage_gate(tmp_path: Path) -> None:
    from support_identity import register

    from openscope.bootstrap import create_app as create_app
    from openscope.infrastructure.system.settings import Settings as Settings

    factors = tmp_path / "factors.csv"
    factors.write_text(
        "factor_id,name,activity_unit,co2e_kg,gwp_basis,scope,status,source,"
        "energy_kwh_per_unit,energy_source,fossil_share,nuclear_share,renewable_share\n"
        "K,Known,kWh,0.2,AR6,2,custom,Synthetic,1,electricity,0.6,0.1,0.3\n"
        "U,Unknown,kWh,0.2,AR6,2,custom,Synthetic,1,electricity,,,\n"
    )
    client = TestClient(
        create_app(
            Settings(
                db_url=f"sqlite:///{tmp_path / 'coverage.db'}",
                datasets=[],
                factor_files=[factors],
                cookie_secure=False,
                registration_enabled=True,
                require_mfa=False,
                require_verified_email=False,
            )
        )
    )
    register(client, "coverage@example.org")
    ids = []
    for year in (2026, 2025, 2024):
        response = client.post(
            "/api/inventories",
            files={
                "file": (
                    "energy.csv",
                    "activity_id,quantity,unit,scope,factor_id,site\n"
                    "a,500000,kWh,2,K,one\nb,500000,kWh,2,U,two\n",
                    "text/csv",
                )
            },
            data={"name": f"Coverage {year}", "reporting_year": str(year)},
        )
        assert response.status_code == 201, response.text
        ids.append(response.json()["id"])
    path = f"/api/inventories/{ids[0]}/disclosure"
    params = dict(
        prior_id=ids[1],
        base_id=ids[2],
        entity_identifier="test",
        entity_scheme="https://example.org/entities",
    )
    response = client.get(path, params=params)
    assert response.status_code == 200, response.text
    d = response.json()
    assert d["ready"]
    assert all(
        r[p] is None
        for r in d["rows"]
        if r["key"] in SOURCE_TOTALS
        for p in ("current", "prior", "base")
    )
    report = client.get(path + "/tagging", params=params).json()
    assert set(SOURCE_TOTALS) <= set(report["missing_data"])
    exported = client.get(path + "/xbrl", params=params)
    assert exported.status_code == 200, exported.text
    root = ET.fromstring(exported.content)
    for key in SOURCE_TOTALS:
        assert root.find("esrs:" + MAPPINGS[key].concept, NS) is None
    assert root.find("esrs:" + MAPPINGS["energy_total"].concept, NS) is not None
    validation = client.get(path + "/xbrl/validation", params=params).json()
    assert validation["valid"] and not validation["filing_compliant"]
    bundle = client.get(path + "/xbrl/bundle", params=params)
    assert bundle.status_code == 200, bundle.text
    with zipfile.ZipFile(io.BytesIO(bundle.content)) as archive:
        assert archive.read("instance.xbrl") == exported.content
    complete = client.get(
        path, params={**params, "grid_fossil": 60, "grid_nuclear": 10, "grid_renewable": 30}
    ).json()
    share = next(r for r in complete["rows"] if r["key"] == "energy_renewable_share")
    assert share["current"] == share["prior"] == share["base"] == pytest.approx(30)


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
