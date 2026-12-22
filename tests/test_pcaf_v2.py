"""Independent synthetic references and strict rejection cases for every claimed v2 method."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import TypedDict

import pytest
from pydantic import ValidationError
from support_types import JsonObject

from openscope.infrastructure.files import pcaf_templates as pcaf__pcaf_templates
from openscope.pcaf.application import calculate_portfolio as pcaf__calculate_portfolio
from openscope.pcaf.schemas import v2 as pcaf__v2


class ReferenceCase(TypedDict):
    """The existing reference-file envelope; portfolio values remain mutation-friendly."""

    id: str
    portfolio: JsonObject
    expected: JsonObject


CASES: list[ReferenceCase] = json.loads(
    (Path(__file__).parent / "reference/pcaf_v2_cases.json").read_text()
)


def case(name: str = "business_loans_unlisted_equity/reported") -> JsonObject:
    return copy.deepcopy(next(c["portfolio"] for c in CASES if c["id"] == name))


def calc(p: JsonObject) -> JsonObject:
    return pcaf__calculate_portfolio.calculate(pcaf__v2.Portfolio.model_validate(p))


@pytest.mark.parametrize("reference", CASES, ids=lambda c: c["id"])
def test_independent_method_reference(reference: ReferenceCase) -> None:
    r = calc(reference["portfolio"])
    line = r["lines"][0]
    ref = reference["expected"]
    for scope in (1, 2, 3):
        expected = ref[f"scope{scope}"]
        if expected is None:
            assert line[f"financed_scope{scope}_tco2e"] is None
        else:
            assert line[f"financed_scope{scope}_tco2e"] == pytest.approx(expected, abs=1e-12)
    assert line["data_quality_score"] == ref["quality"]
    assert r["coverage"] == 1
    assert r["standard_sha256"] == pcaf__v2.STANDARD_SHA256
    assert line["trace"] and line["methodology_reference"]
    assert r["filing_compliant"] is False
    # No non-finite output anywhere, including extreme finance inputs.
    json.dumps(r, allow_nan=False)


def test_templates_have_independent_references_and_validate() -> None:
    assert set(pcaf__pcaf_templates.templates()) == {c["id"] for c in CASES}
    for key, value in pcaf__pcaf_templates.templates().items():
        assert value == case(key)
        pcaf__v2.Portfolio.model_validate(value)


def test_listing_status_changes_denominator_not_just_label() -> None:
    p = case()
    e = p["exposures"][0]
    e["asset"]["listed"] = True
    with pytest.raises(ValidationError, match="valuation basis"):
        pcaf__v2.Portfolio.model_validate(p)
    e["valuation"] = case("listed_equity_corporate_bonds/reported")["exposures"][0]["valuation"]
    assert calc(p)["lines"][0]["attribution_factor"] == 0.1
    # Private issuer corporate bonds use debt + equity, not EVIC.
    e["asset_class"] = "listed_equity_corporate_bonds"
    e["asset"].update(listed=False, instrument="corporate_bond")
    e["valuation"] = case()["exposures"][0]["valuation"]
    assert calc(p)["total_financed_tco2e"] == 420


def test_negative_equity_is_zero_not_deducted_and_equity_gets_no_allocation() -> None:
    p = case()
    e = p["exposures"][0]
    e["valuation"].update(equity=-500, debt=1000)
    assert calc(p)["lines"][0]["attribution_factor"] == 0.1
    e["asset"]["instrument"] = "unlisted_equity"
    assert calc(p)["total_financed_tco2e"] == 0
    e["valuation"]["debt"] = 0
    with pytest.raises(ValidationError, match="positive"):
        pcaf__v2.Portfolio.model_validate(p)


def test_fx_normalizes_ratio_quality_and_exclusion_coverage() -> None:
    p = case()
    e = p["exposures"][0]
    e["outstanding"].update(amount=100, currency="USD")
    e["valuation"].update(equity=200, debt=300)  # EUR 500
    e["scope3"].update(verified=True, verification_reference="Synthetic assurance")
    p["fx_rates"] = [
        dict(
            currency="USD",
            portfolio_currency_per_unit=0.5,
            as_of=p["reporting_date"],
            source="Synthetic FX",
        )
    ]
    p["exposures"].append(
        dict(
            status="excluded",
            id="excluded",
            name="Unsupported structure",
            asset_class="use_of_proceeds",
            outstanding=dict(
                amount=50, currency="EUR", as_of=p["reporting_date"], source="Synthetic"
            ),
            reason="No look-through methodology implemented",
        )
    )
    p["total_portfolio_outstanding"] = 100
    r = calc(p)
    assert r["lines"][0]["attribution_factor"] == 0.1
    assert r["coverage"] == 0.5 and r["scope3_coverage"] == 0.5
    assert r["weighted_data_quality_score"] == 2
    assert r["weighted_scope3_data_quality_score"] == 1
    assert r["excluded_outstanding_amount"] == 50
    assert r["calculation_complete"] is False
    assert r["by_asset_class"]["use_of_proceeds"]["coverage"] == 0
    assert r["by_asset_class"]["use_of_proceeds"]["weighted_data_quality_score"] is None


def test_different_currencies_in_revenue_and_factor_have_explicit_conversion() -> None:
    p = case("business_loans_unlisted_equity/economic_revenue")
    e = p["exposures"][0]
    e["emissions"]["revenue"].update(amount=10000, currency="USD")
    p["fx_rates"] = [
        dict(
            currency="USD",
            portfolio_currency_per_unit=0.5,
            as_of=p["reporting_date"],
            source="Synthetic FX",
        )
    ]
    r = calc(p)
    assert r["financed_scope1_tco2e"] == 50
    e["scope3"] = dict(
        method="economic_revenue",
        source="Synthetic Scope 3 intensity",
        revenue=e["emissions"]["revenue"],
        tco2e_per_currency=0.2,
        factor_currency="EUR",
        factor_year=2025,
        sector="manufacturing",
        geography="DE",
    )
    r = calc(p)
    assert r["financed_scope3_tco2e"] == 100
    assert r["weighted_scope3_data_quality_score"] == 4


def test_vehicle_unknown_value_is_conservative_but_repaid_is_zero() -> None:
    p = case("vehicle/fuel")
    e = p["exposures"][0]
    e.update(valuation=None, missing_valuation_reason="Vehicle origination price unavailable")
    assert calc(p)["lines"][0]["attribution_factor"] == 1
    assert calc(p)["financed_scope1_tco2e"] == 2
    e["outstanding"]["amount"] = 0
    p["total_portfolio_outstanding"] = 0
    r = calc(p)
    assert r["total_financed_tco2e"] == 0 and r["lines"][0]["attribution_factor"] == 0
    assert r["coverage"] is None and r["weighted_data_quality_score"] is None


def test_origination_values_are_not_forced_to_reporting_date_or_silently_capped() -> None:
    p = case("mortgages/building_energy_label")
    e = p["exposures"][0]
    assert e["valuation"]["as_of"] == "2020-01-01"
    e["outstanding"]["amount"] = 2000
    p["total_portfolio_outstanding"] = 2000
    r = calc(p)
    assert r["lines"][0]["attribution_factor"] == 2
    assert r["calculation_complete"] is False
    assert r["financed_scope1_tco2e"] == pytest.approx(0.2)


def test_missing_scope3_is_not_zero_and_is_a_coverage_issue_for_corporates() -> None:
    p = case()
    p["exposures"][0]["scope3"] = None
    r = calc(p)
    assert r["lines"][0]["financed_scope3_tco2e"] is None
    assert r["scope3_coverage"] == 0 and r["weighted_scope3_data_quality_score"] is None
    assert r["calculation_complete"] is False
    assert any(i["code"] == "scope3-missing" for i in r["issues"])
    p["exposures"][0]["scope3"] = dict(method="reported", tco2e=0, source="Measured zero")
    assert calc(p)["scope3_coverage"] == 1
    assert calc(p)["calculation_complete"] is True


def test_sovereign_gross_and_lulucf_not_netted_into_core_total() -> None:
    r = calc(case("sovereign/verified"))
    s = r["lines"][0]["sovereign"]
    assert r["financed_scope1_tco2e"] == 100
    assert s["financed_scope1_including_lulucf_tco2e"] == 90
    assert s["financed_consumption_tco2e"] == 140
    assert r["total_financed_tco2e"] == 120
    p = case("sovereign/verified")
    p["exposures"][0]["asset"].pop("lulucf_net_tco2e")
    p["exposures"][0]["asset"].pop("lulucf_source")
    assert any(i["code"] == "sovereign-lulucf-missing" for i in calc(p)["issues"])


def test_separate_quality_weights_known_scope3_only() -> None:
    p = case()
    e = copy.deepcopy(p["exposures"][0])
    e["id"] = "second"
    e["outstanding"]["amount"] = 300
    e["emissions"].update(verified=True, verification_reference="Assurance")
    e["scope3"] = None
    p["exposures"].append(e)
    p["total_portfolio_outstanding"] = 400
    r = calc(p)
    assert r["weighted_data_quality_score"] == 1.25
    assert r["weighted_scope3_data_quality_score"] == 2
    assert r["scope3_coverage"] == 0.25
    assert (
        r["by_asset_class"]["business_loans_unlisted_equity"]["weighted_data_quality_score"] == 1.25
    )


@pytest.mark.parametrize(
    "path,value",
    [
        ("currency", "ZZZ"),
        ("schema_version", 3),
        ("standard_edition", "latest"),
        ("consolidation", "equity_share"),
        ("total_portfolio_outstanding", 99),
        ("significance_threshold_percent", 101),
        ("boundary_description", "   "),
        ("exposures.0.outstanding.amount", float("inf")),
        ("exposures.0.outstanding.currency", "ZZZ"),
        ("exposures.0.outstanding.as_of", "2025-12-30"),
        ("exposures.0.origination_date", "2026-01-01"),
        ("exposures.0.valuation.as_of", "2026-01-01"),
        ("exposures.0.valuation.debt", float("nan")),
        ("exposures.0.valuation.debt", -1),
        ("exposures.0.valuation.amount", 1000),
        ("exposures.0.valuation.currency", "ZZZ"),
        ("exposures.0.emissions_year", 2026),
        ("exposures.0.emissions.verified", True),
        ("exposures.0.emissions.scope1_tco2e", float("nan")),
        ("exposures.0.scope3.verified", True),
        ("exposures.0.asset.kind", "vehicle"),
        ("exposures.0.asset.instrument", "listed_equity"),
        ("exposures.0.asset_class", "sub_sovereign_debt"),
    ],
)
def test_strict_finance_and_evidence_rejections(path: str, value: object) -> None:
    p = case()
    target = p
    parts = path.split(".")
    for k in parts[:-1]:
        target = target[int(k)] if isinstance(target, list) else target[k]
    k = parts[-1]
    target[int(k) if isinstance(target, list) else k] = value
    with pytest.raises(ValidationError):
        pcaf__v2.Portfolio.model_validate(p)


@pytest.mark.parametrize(
    "change", ["missing", "duplicate", "wrong_date", "base_rate", "extra", "zero", "unknown"]
)
def test_fx_rejections(change: str) -> None:
    p = case()
    p["exposures"][0]["outstanding"]["currency"] = "USD"
    f = dict(
        currency="USD", portfolio_currency_per_unit=1, as_of=p["reporting_date"], source="FX source"
    )
    p["fx_rates"] = [f]
    if change == "missing":
        p["fx_rates"] = []
    if change == "duplicate":
        p["fx_rates"].append(copy.deepcopy(f))
    if change == "wrong_date":
        f["as_of"] = "2025-12-30"
    if change == "base_rate":
        f["currency"] = "EUR"
    if change == "extra":
        p["fx_rates"].append(dict(f, currency="GBP"))
    if change == "zero":
        f["portfolio_currency_per_unit"] = 0
    if change == "unknown":
        f["currency"] = "ZZZ"
    with pytest.raises(ValidationError):
        pcaf__v2.Portfolio.model_validate(p)


@pytest.mark.parametrize(
    "name,field,value",
    [
        ("mortgages/building_energy_label", "asset.floor_area_m2", None),
        ("mortgages/building_energy_label", "asset.energy_label_source", None),
        ("mortgages/building_statistical_area", "emissions.geography", "FR"),
        ("mortgages/building_statistical_area", "emissions.property_type", "warehouse"),
        ("mortgages/building_energy_label", "valuation.as_of", "2025-12-31"),
        ("vehicle/distance_score_1", "asset.make_model", None),
        ("vehicle/distance_score_4", "asset.vehicle_type", None),
        ("vehicle/distance_score_4", "emissions.distance_basis", "actual"),
        ("vehicle/distance_score_1", "emissions.geography", "FR"),
        (
            "business_loans_unlisted_equity/physical_energy",
            "emissions.activities.0.factor_unit",
            "kg",
        ),
        (
            "business_loans_unlisted_equity/physical_energy",
            "emissions.activities.0.factor_year",
            2026,
        ),
        ("business_loans_unlisted_equity/physical_energy", "emissions.process_scope1_tco2e", None),
        (
            "business_loans_unlisted_equity/economic_revenue",
            "emissions.revenue.as_of",
            "2024-12-31",
        ),
        (
            "business_loans_unlisted_equity/economic_assets",
            "scope3",
            dict(method="reported", tco2e=1, source="X"),
        ),
        ("sovereign/verified", "asset.boundary", "consumption"),
        ("sovereign/verified", "valuation.currency", "EUR"),
        ("sovereign/verified", "asset.gdp_year", 2024),
    ],
)
def test_asset_specific_rejections(name: str, field: str, value: object) -> None:
    p = case(name)
    target = p["exposures"][0]
    parts = field.split(".")
    for k in parts[:-1]:
        target = target[int(k)] if isinstance(target, list) else target[k]
    target[parts[-1]] = value
    with pytest.raises(ValidationError):
        pcaf__v2.Portfolio.model_validate(p)


def test_extreme_but_finite_values_never_overflow() -> None:
    p = case()
    e = p["exposures"][0]
    e["outstanding"]["amount"] = 1e30
    p["total_portfolio_outstanding"] = 1e30
    e["valuation"].update(equity=0, debt=1e-12)
    e["emissions"]["scope1_tco2e"] = 1e30
    r = calc(p)
    json.dumps(r, allow_nan=False)
    e["valuation"]["debt"] = 1e-300
    with pytest.raises(ValidationError):
        pcaf__v2.Portfolio.model_validate(p)


def test_supported_fallback_valuations_have_explicit_provenance() -> None:
    p = case()
    v = p["exposures"][0]["valuation"]
    p["exposures"][0]["valuation"] = dict(
        basis="total_assets",
        amount=1000,
        currency="EUR",
        as_of=v["as_of"],
        source="Synthetic balance sheet",
        fallback_reason="Debt/equity split unavailable",
    )
    assert calc(p)["financed_scope1_tco2e"] == 100
    p = case("project_finance/reported")
    p["exposures"][0]["valuation"] = dict(
        basis="project_value_at_origination",
        amount=1000,
        currency="EUR",
        as_of="2020-01-01",
        source="Synthetic project origination value",
        fallback_reason="Project lacks standalone balance sheet",
    )
    assert calc(p)["financed_scope1_tco2e"] == 100
    p["exposures"][0]["valuation"]["fallback_reason"] = None
    with pytest.raises(ValidationError):
        pcaf__v2.Portfolio.model_validate(p)


def test_all_excluded_and_duplicate_id_controls() -> None:
    p = case()
    e = p["exposures"][0]
    excluded = dict(
        status="excluded",
        id=e["id"],
        name=e["name"],
        asset_class="sub_sovereign_debt",
        outstanding=e["outstanding"],
        reason="No supported sub-sovereign method",
    )
    p["exposures"] = [excluded]
    r = calc(p)
    assert r["coverage"] == 0 and r["total_financed_tco2e"] == 0
    assert not r["calculation_complete"] and r["weighted_data_quality_score"] is None
    p["exposures"].append(copy.deepcopy(excluded))
    p["total_portfolio_outstanding"] = 200
    with pytest.raises(ValidationError, match="unique"):
        pcaf__v2.Portfolio.model_validate(p)


def test_corporate_verified_and_frozen_value_dates() -> None:
    p = case()
    e = p["exposures"][0]
    e["emissions"].update(verified=True, verification_reference="Synthetic independent assurance")
    assert calc(p)["weighted_data_quality_score"] == 1
    p = case("mortgages/building_energy_label")
    e = p["exposures"][0]
    e["valuation"].update(
        basis="latest_property_value_frozen",
        as_of="2023-12-31",
        first_accounting_date="2023-12-31",
        fallback_reason="Origination value unavailable",
    )
    assert calc(p)["lines"][0]["attribution_factor"] == 0.1
    e["valuation"]["first_accounting_date"] = "2022-12-31"
    with pytest.raises(ValidationError):
        pcaf__v2.Portfolio.model_validate(p)


def test_stale_emissions_and_factor_vintages_are_visible_not_silently_rebased() -> None:
    p = case("business_loans_unlisted_equity/physical_energy")
    e = p["exposures"][0]
    e["emissions_year"] = 2024
    e["emissions_period_start"] = "2024-01-01"
    e["emissions_period_end"] = "2024-12-31"
    r = calc(p)
    warnings = r["lines"][0]["warnings"]
    assert any("Emissions year" in w for w in warnings)
    assert any("Factor vintage" in w for w in warnings)
    assert r["financed_scope1_tco2e"] == pytest.approx(0.3)


def test_reconciliation_rounding_never_invents_negative_exclusions_or_overcoverage() -> None:
    p = case()
    p["total_portfolio_outstanding"] = 99.999
    r = calc(p)
    assert r["coverage"] == 1 and r["scope3_coverage"] == 1
    assert r["excluded_outstanding_amount"] == 0
    assert r["reconciliation_difference"] == pytest.approx(-0.001)


@pytest.mark.parametrize(
    "field,value",
    [
        ("emissions_period_start", "2025-06-01"),
        ("emissions_period_end", "2026-01-01"),
        ("emissions_year", 2024),
    ],
)
def test_explicit_annual_period_boundaries(field: str, value: object) -> None:
    p = case()
    p["exposures"][0][field] = value
    with pytest.raises(ValidationError):
        pcaf__v2.Portfolio.model_validate(p)
