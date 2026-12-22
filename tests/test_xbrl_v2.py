"""Independent values, corruptions, coverage boundaries and secured HTTP export contracts."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient
from support_assertions import required_element, required_text
from support_identity import register
from support_types import XbrlClients

from openscope.bootstrap import create_app as create_app
from openscope.infrastructure.serialization.xbrl_validation import (
    validate_instance as validate_instance,
)
from openscope.infrastructure.serialization.xbrl_xml import NS as NS
from openscope.infrastructure.system.settings import Settings as Settings
from openscope.reporting.composition import export_bundle as export_bundle
from openscope.reporting.composition import to_xbrl as to_xbrl
from openscope.reporting.composition import validation_report as validation_report
from openscope.reporting.domain.models import Disclosure as Disclosure
from openscope.reporting.domain.models import Framework as Framework
from openscope.reporting.domain.models import Row as Row
from openscope.reporting.domain.xbrl_catalog import BASE_AXIS as BASE_AXIS
from openscope.reporting.domain.xbrl_catalog import BASE_MEMBER as BASE_MEMBER
from openscope.reporting.domain.xbrl_catalog import CATEGORY_MEMBERS as CATEGORY_MEMBERS
from openscope.reporting.domain.xbrl_catalog import MAPPINGS as MAPPINGS
from openscope.reporting.domain.xbrl_catalog import TAXONOMY_ID as TAXONOMY_ID
from openscope.reporting.domain.xbrl_coverage import tagging_report as tagging_report
from openscope.shared.reporting import Scope3Category

ROOT = Path(__file__).resolve().parents[1]


def sample() -> Disclosure:
    data = json.loads((ROOT / "examples/xbrl_validation_fixture.json").read_text())
    data["framework"] = Framework.ESRS
    data["rows"] = [Row(**r) for r in data["rows"]]
    return Disclosure(**data)


def make(d: Disclosure | None = None) -> str:
    return to_xbrl(d or sample(), "Example & Sons", "https://example.org/entities")


def facts(xml: str) -> tuple[ET.Element, list[ET.Element]]:
    root = ET.fromstring(xml)
    return root, [e for e in root if e.tag.startswith("{" + NS["esrs"] + "}")]


def test_all_35_reviewed_mappings_105_facts_exact_units_and_values() -> None:
    d = sample()
    root, rows = facts(make(d))
    assert len(rows) == 105 and len(MAPPINGS) == 35
    assert validate_instance(make(d)) == []
    assert root.findtext(".//xbrli:identifier", namespaces=NS) == "Example & Sons"

    def by_concept(name: str) -> ET.Element:
        return required_element(root, "esrs:" + name, NS)

    assert (
        by_concept(
            "PercentageOfScope1GreenhouseGasEmissionsFromRegulatedEmissionTradingSchemes"
        ).text
        == "0.250000"
    )
    assert by_concept("PercentageOfRenewableSourcesInTotalEnergyConsumption").text == "0.300000"
    assert (
        by_concept("GHGEmissionsIntensityLocationbasedTotalGHGEmissionsPerNetRevenue").text
        == "0.000240000"
    )
    assert (
        by_concept("GHGEmissionsIntensityMarketbasedTotalGHGEmissionsPerNetRevenue").text
        == "0.000230000"
    )
    assert by_concept("EnergyConsumptionRelatedToOwnOperations").text == "100.000"
    assert by_concept("LocationBasedGreenhouseGasEmissions").text == "240.000"
    assert by_concept("MarketBasedGreenhouseGasEmissions").text == "230.000"
    denominator = root.findtext(
        "xbrli:unit[@id='tCO2e_per_currency']/xbrli:divide/xbrli:unitDenominator/xbrli:measure",
        namespaces=NS,
    )
    assert denominator == "iso4217:EUR"
    for index, member in enumerate(CATEGORY_MEMBERS, 1):
        contexts = [
            c
            for c in root.findall("xbrli:context", NS)
            if any(
                m.text == "esrs:" + member
                for m in c.findall("xbrli:scenario/xbrldi:explicitMember", NS)
            )
        ]
        assert len(contexts) == 3
        for c in contexts:
            fact = required_element(
                root, f"esrs:GrossScope3GreenhouseGasEmissions[@contextRef='{c.get('id')}']", NS
            )
            assert float(required_text(fact)) == index


def test_comparative_baseline_is_not_lost_when_prior_has_same_year() -> None:
    d = sample()
    d.base_year = d.prior_year
    root, rows = facts(make(d))
    assert len(rows) == 105
    baselines = root.findall(
        "xbrli:context/xbrli:scenario/xbrldi:explicitMember[@dimension='esrs:" + BASE_AXIS + "']",
        NS,
    )
    assert baselines and all(m.text == "esrs:" + BASE_MEMBER for m in baselines)


def test_missing_omitted_zero_retained_and_coverage_not_compliance() -> None:
    d = sample()
    d.rows[0].current = None
    d.rows[0].prior = None
    d.rows[0].base = None
    d.rows[1].current = 0
    # Do not provide a full reconciliation when independently exercising sparse fact emission.
    d.rows = [d.rows[0], d.rows[1], Row("unsupported", "unknown", "test", "MWh", 5)]
    root, rows = facts(make(d))
    assert len(rows) == 3 and any(r.text == "0.000" for r in rows)
    coverage = tagging_report(d)
    assert coverage["missing_data"] == ["scope1"]
    assert coverage["unmapped_details"][0]["key"] == "unsupported"
    assert coverage["coverage"] == dict(
        source_rows=3,
        mapped_rows=2,
        populated_mapped_rows=1,
        unmapped_rows=1,
        denominator="Application disclosure rows only, not ESRS requirements",
    )
    assert coverage["filing_compliant"] is False


@pytest.mark.parametrize(
    "change,match",
    [
        ("percent", "Percentage"),
        ("unit", "unit mismatch"),
        ("currency", "currency"),
        ("negative", "Negative"),
        ("infinite", "finite"),
        ("prior", "precede"),
        ("base", "follow"),
        ("duplicate", "Duplicate"),
        ("total", "reconcile"),
        ("year", "calendar"),
    ],
)
def test_source_errors_fail_closed(change: str, match: str) -> None:
    d = sample()
    if change == "percent":
        next(r for r in d.rows if r.key == "scope1_ets").current = 101
    if change == "unit":
        d.rows[0].unit = "kgCO2e"
    if change == "currency":
        d.revenue_currency = "ZZZ"
    if change == "negative":
        d.rows[0].current = -1
        d.rows = [d.rows[0]]
    if change == "infinite":
        d.rows[0].current = float("inf")
    if change == "prior":
        d.prior_year = 2026
    if change == "base":
        d.base_year = 2026
    if change == "duplicate":
        d.rows.append(copy.deepcopy(d.rows[0]))
    if change == "total":
        next(r for r in d.rows if r.key == "total_location").current = 250
    if change == "year":
        d.reporting_year = 0
    with pytest.raises(ValueError, match=match):
        make(d)
    report = validation_report(d, "Example", "https://example.org")
    assert not report["valid"] and report["xml_sha256"] is None


@pytest.mark.parametrize(
    "pin", ["esrs-revised-draft-2026", "https://attacker.example/schema.xsd", "", "2024"]
)
def test_unapproved_taxonomy_never_falls_back(pin: str) -> None:
    with pytest.raises(ValueError, match="Unsupported taxonomy"):
        tagging_report(sample(), pin)
    with pytest.raises(ValueError, match="Unsupported taxonomy"):
        to_xbrl(sample(), "ID", "https://example.org", pin)


@pytest.mark.parametrize(
    "scheme",
    [
        "file:///etc/passwd",
        "javascript:alert(1)",
        "https://a:b@example.org",
        "not-a-uri",
        "https://example.org/with space",
    ],
)
def test_library_rejects_invalid_entity_scheme(scheme: str) -> None:
    with pytest.raises(ValueError, match="scheme"):
        to_xbrl(sample(), "ID", scheme)


@pytest.mark.parametrize(
    "change,expected",
    [
        ('unitRef="tCO2e"', 'unitRef="broken"'),
        ("utr:MWh", "utr:kg"),
        ('decimals="3"', 'decimals="INF"'),
        (CATEGORY_MEMBERS[0], "FakeMember"),
        ("<xbrli:startDate>2025-01-01", "<xbrli:startDate>2025-03-01"),
        (
            "https://xbrl.efrag.org/taxonomy/esrs/2023-12-22/esrs_all.xsd",
            "https://attacker.example/schema.xsd",
        ),
    ],
)
def test_generated_subset_corruptions_are_detected(change: str, expected: str) -> None:
    assert validate_instance(make().replace(change, expected, 1))


def test_unsafe_xml_and_broken_markup_are_not_parsed() -> None:
    assert validate_instance('<!DOCTYPE x [<!ENTITY y SYSTEM "file:///etc/passwd">]><x/>')
    assert validate_instance("<unclosed>")
    assert validate_instance("x" * (2 * 1024 * 1024 + 1))


def test_bundle_is_self_describing_and_digest_matches() -> None:
    d = sample()
    with zipfile.ZipFile(io.BytesIO(export_bundle(d, "ID", "https://example.org"))) as z:
        assert set(z.namelist()) == {
            "instance.xbrl",
            "source-disclosure.json",
            "coverage.json",
            "validation.json",
            "taxonomy-manifest.json",
        }
        validation = json.loads(z.read("validation.json"))
        assert (
            validation["valid"]
            and validation["xml_sha256"] == hashlib.sha256(z.read("instance.xbrl")).hexdigest()
        )
        assert validation["independent_processor"] == "not_run_in_request"
        assert (
            validation["formula_completeness"] == "not_evaluated"
            and not validation["filing_compliant"]
        )
        assert json.loads(z.read("taxonomy-manifest.json"))["mapping_version"] == "inventory-e1-v2"


@pytest.fixture(scope="module")
def clients(tmp_path_factory: pytest.TempPathFactory) -> XbrlClients:
    folder = tmp_path_factory.mktemp("xbrl-api")
    f = folder / "factors.csv"
    f.write_text(
        "factor_id,name,activity_unit,co2e_kg,gwp_basis,scope,status,sourc"
        "e,year\nTEST,Test,kg,5,AR6,1,custom,Synthetic fixture,2025\n"
    )
    app = create_app(
        Settings(
            db_url=f"sqlite:///{folder}/test.db",
            datasets=[],
            factor_files=[f],
            cookie_secure=False,
            registration_enabled=True,
            require_mfa=False,
            require_verified_email=False,
        )
    )
    a, b = TestClient(app), TestClient(app)
    register(a, "xbrl-a@example.org")
    register(b, "xbrl-b@example.org")
    ids = []
    for year in [2025, 2024, 2020]:
        r = a.post(
            "/api/inventories",
            files={
                "file": (
                    "reference.csv",
                    "activity_id,description,quantity,unit,scope,factor_id\na,Test,10,kg,1,TEST\n",
                    "text/csv",
                )
            },
            data={"name": f"Reference {year}", "reporting_year": str(year)},
        )
        assert r.status_code == 201, r.text
        ids.append(r.json()["id"])
    return a, b, ids


def test_api_catalog_options_validation_bundle_and_tenant_isolation(clients: XbrlClients) -> None:
    a, b, ids = clients
    i, prior, base = ids
    path = f"/api/inventories/{i}/disclosure"
    catalog = a.get("/api/xbrl/taxonomies").json()
    assert catalog["supported"][0]["id"] == TAXONOMY_ID
    params: dict[str, str | int | float] = dict(
        taxonomy_id=TAXONOMY_ID,
        entity_identifier="Example",
        entity_scheme="https://example.org",
        prior_id=prior,
        base_id=base,
        net_revenue=1000,
        revenue_currency="EUR",
        ets_share=0.25,
    )
    r = a.get(path + "/xbrl/validation", params=params)
    assert r.status_code == 200, r.text
    v = r.json()
    assert v["valid"], v
    exported = a.get(path + "/xbrl", params=params)
    assert exported.status_code == 200, exported.text
    assert hashlib.sha256(exported.content).hexdigest() == v["xml_sha256"]
    assert exported.headers["cache-control"] == "no-store"
    bundle = a.get(path + "/xbrl/bundle", params=params)
    assert bundle.status_code == 200
    with zipfile.ZipFile(io.BytesIO(bundle.content)) as z:
        assert z.read("instance.xbrl") == exported.content
    assert a.get(path + "/tagging", params=params).json() == v["coverage"]
    for suffix in ["/tagging", "/xbrl", "/xbrl/validation", "/xbrl/bundle"]:
        assert b.get(path + suffix, params=params).status_code == 404
        for key in ["prior_id", "base_id"]:
            own = b.post(
                "/api/inventories",
                files={
                    "file": (
                        "test.csv",
                        (
                            "activity_id,description,quantity,unit,scope,factor_id\na,Test,10,k"
                            "g,1,TEST\n"
                        ),
                        "text/csv",
                    )
                },
                data={"name": "Own", "reporting_year": "2025"},
            ).json()["id"]
            assert (
                b.get(
                    f"/api/inventories/{own}/disclosure" + suffix,
                    params={
                        **{k: v for k, v in params.items() if k not in {("prior_id"), ("base_id")}},
                        key: prior,
                    },
                ).status_code
                == 404
            )
    assert (
        a.get(
            path + "/xbrl", params={**params, "taxonomy_id": "esrs-revised-draft-2026"}
        ).status_code
        == 422
    )
    assert a.get(path + "/xbrl", params={**params, "net_revenue": -1}).status_code == 422
    assert not a.get(path + "/xbrl/validation", params={**params, "entity_identifier": ""}).json()[
        "valid"
    ]
    assert a.get(path + "/xbrl", params={**params, "entity_identifier": ""}).status_code == 422


def test_category_existing_only_in_baseline_is_included_in_disclosure() -> None:
    from support_reporting import period

    from openscope.reporting.application.build_disclosure import build as build

    current = period(1, 1, 1)
    base = period(1, 1, 1, year=2020)
    # Move the only baseline Scope 3 line to an otherwise absent category.
    for result in base.inventory.results:
        if result.scope3_category is not None:
            result.scope3_category = Scope3Category.INVESTMENTS
    d = build(current, base=base)
    row = next(r for r in d.rows if r.key == "scope3_cat_15")
    assert row.base == 1
    xml = make(d)
    assert "Category15InvestmentsMember" in xml


def test_namespace_rebinding_cannot_change_unit_qname_semantics() -> None:
    assert validate_instance(make().replace(NS["utr"], "https://attacker.example/units")) == [
        "Unapproved namespace binding"
    ]
