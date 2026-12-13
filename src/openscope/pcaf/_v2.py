"""Transitional unchanged v2 implementation, awaiting independently gated 7b–7d.

This is not a pure domain module: the original template file reader remains here
until the template-adapter step. No new method or calculation policy is added.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from openscope.pcaf.domain.models import AssetClass
from openscope.pcaf.schemas.v2 import (
    CORPORATE,
    EDITION,
    NEW_CLASSES,
    STANDARD_SHA256,
    STANDARD_URL,
    Building,
    BuildingEstimate,
    Company,
    Economic,
    Excluded,
    Included,
    Physical,
    Portfolio,
    Reported,
    Sovereign,
    factor_years,
)


def method_values(e: Included, p: Portfolio) -> tuple[float, float, int, bool]:
    """Return scope 1, scope 2, quality, and whether values are already financed."""
    m = e.emissions
    if isinstance(m, Reported):
        return m.scope1_tco2e, m.scope2_tco2e, 1 if m.verified else 2, False
    if isinstance(m, Physical):
        values = {
            s: sum(
                a.quantity * a.factor_kgco2e_per_unit / 1000 for a in m.activities if a.scope == s
            )
            for s in (1, 2)
        }
        score = {
            "physical_energy": 2,
            "physical_production": 3,
            "vehicle_fuel": 1,
            "building_energy": 1 if m.supplier_specific else 2,
        }[m.method]
        return values[1] + m.process_scope1_tco2e, values[2], score, False
    if isinstance(m, Economic):
        i = m.intensity
        if m.method == "economic_revenue":
            assert m.revenue is not None
            amount = p.converted(m.revenue, i.currency)
        else:
            amount = p.converted(e.outstanding, i.currency) * (m.asset_turnover or 1)
        return (
            amount * i.scope1_tco2e_per_unit,
            amount * i.scope2_tco2e_per_unit,
            4 if m.method == "economic_revenue" else 5,
            m.method != "economic_revenue",
        )
    if isinstance(m, BuildingEstimate):
        assert isinstance(e.asset, Building)
        energy = m.annual_energy * (
            1 if m.method == "building_average" else (e.asset.floor_area_m2 or 0)
        )
        return (
            energy * m.factor_scope1_kgco2e_per_kwh / 1000,
            energy * m.factor_scope2_kgco2e_per_kwh / 1000,
            {"building_energy_label": 3, "building_statistical_area": 4, "building_average": 5}[
                m.method
            ],
            False,
        )
    distance = m.annual_distance_km / 100
    score = (
        (1 if m.distance_basis == "actual" else 2 if m.distance_basis == "local_statistics" else 3)
        if m.efficiency_basis == "make_model"
        else (4 if m.efficiency_basis == "vehicle_type" else 5)
    )
    return (
        distance * m.fuel_litres_per_100km * m.fuel_factor_kgco2e_per_litre / 1000,
        distance * m.electricity_kwh_per_100km * m.electricity_factor_kgco2e_per_kwh / 1000,
        score,
        False,
    )


def calculate(p: Portfolio) -> dict[str, Any]:
    lines: list[dict[str, Any]] = []
    exclusions: list[dict[str, Any]] = []
    issues: list[dict[str, str]] = []
    groups: dict[str, dict[str, Any]] = {}
    for e in p.exposures:
        amount = p.converted(e.outstanding, p.currency)
        group = groups.setdefault(
            e.asset_class,
            {
                "outstanding_amount": 0.0,
                "included_outstanding": 0.0,
                "scope3_outstanding": 0.0,
                "quality_numerator": 0.0,
                "scope3_quality_numerator": 0.0,
                "financed_scope1_tco2e": 0.0,
                "financed_scope2_tco2e": 0.0,
                "financed_scope3_tco2e": 0.0,
            },
        )
        group["outstanding_amount"] += amount
        if isinstance(e, Excluded):
            exclusions.append(
                {
                    "id": e.id,
                    "asset_class": e.asset_class,
                    "outstanding_amount": amount,
                    "reason": e.reason,
                }
            )
            issues.append({"code": "excluded-position", "exposure_id": e.id, "detail": e.reason})
            continue
        group["included_outstanding"] += amount
        s1, s2, score, direct = method_values(e, p)
        warnings = []
        if e.valuation:
            denom = e.valuation.value() * p.rate(e.valuation.currency)
            ratio: float | None = amount / denom
            # Negative book equity is set to zero, not deducted from debt (standard fn 42/75).
            if (e.valuation.equity or 0) < 0:
                warnings.append("Negative equity set to zero in the denominator")
                if isinstance(e.asset, Company) and e.asset.instrument == "unlisted_equity":
                    ratio = 0.0
                    warnings.append("No emissions attributed to negative-equity equity investment")
            if e.valuation.as_of.year != p.reporting_date.year and e.asset_class in CORPORATE:
                warnings.append(
                    "Financial valuation predates reporting year; review latest availability"
                )
            if e.valuation.basis == "latest_property_value_frozen":
                warnings.append(
                    "Fallback property value must remain frozen across future snapshots"
                )
            if e.valuation.fallback_reason:
                warnings.append(f"Valuation fallback: {e.valuation.fallback_reason}")
        elif direct:
            ratio = None
        else:
            ratio = 0.0 if amount == 0 else 1.0
            warnings.append("Unknown vehicle origination value: conservative 100% attribution")
        if ratio is not None and ratio > 1:
            warnings.append(
                "Attribution exceeds 100%; not silently capped; review financial inputs"
            )
            issues.append(
                {"code": "attribution-over-one", "exposure_id": e.id, "detail": warnings[-1]}
            )
        multiplier = 1.0 if direct else (ratio or 0)
        financed3 = None
        score3 = None
        if e.scope3:
            m3 = e.scope3
            if m3.method == "reported":
                emissions3 = m3.tco2e or 0
                score3 = 1 if m3.verified else 2
            else:
                assert m3.revenue is not None and m3.factor_currency is not None
                emissions3 = p.converted(m3.revenue, m3.factor_currency) * (
                    m3.tco2e_per_currency or 0
                )
                score3 = 4
            if ratio is None:
                raise ValueError("Scope 3 attribution requires a known valuation denominator")
            financed3 = ratio * emissions3
            group["scope3_outstanding"] += amount
            group["scope3_quality_numerator"] += amount * score3
        elif e.asset_class in CORPORATE:
            issues.append(
                {
                    "code": "scope3-missing",
                    "exposure_id": e.id,
                    "detail": "Borrower/project Scope 3 missing, not zero",
                }
            )
        if isinstance(e.asset, Sovereign) and e.asset.lulucf_net_tco2e is None:
            issues.append(
                {
                    "code": "sovereign-lulucf-missing",
                    "exposure_id": e.id,
                    "detail": "Sovereign Scope 1 including LULUCF also required",
                }
            )
        if e.emissions_year != p.reporting_date.year:
            warnings.append("Emissions year differs from reporting year")
        if any(y != e.emissions_year for y in factor_years(e)):
            warnings.append("Factor vintage differs from emissions year")
        values = {
            "financed_scope1_tco2e": multiplier * s1,
            "financed_scope2_tco2e": multiplier * s2,
            "financed_scope3_tco2e": financed3,
        }
        for key, value in values.items():
            group[key] += value or 0
        group["quality_numerator"] += amount * score
        sovereign = None
        if isinstance(e.asset, Sovereign):
            sovereign = {
                "boundary": e.asset.boundary,
                "financed_scope1_including_lulucf_tco2e": (
                    (ratio or 0) * (s1 + e.asset.lulucf_net_tco2e)
                    if e.asset.lulucf_net_tco2e is not None
                    else None
                ),
                "financed_consumption_tco2e": (
                    (ratio or 0) * e.asset.consumption_tco2e
                    if e.asset.consumption_tco2e is not None
                    else None
                ),
            }
            if e.asset.gdp_year != p.reporting_date.year:
                warnings.append("PPP GDP year differs from reporting year")
            warnings.append("Sovereign emissions overlap other asset classes; disclose separately")
        lines.append(
            {
                "id": e.id,
                "name": e.name,
                "asset_class": e.asset_class,
                "outstanding_amount": amount,
                "attribution_factor": ratio,
                "uncapped_attribution_factor": ratio,
                "method": e.emissions.method,
                "emissions_period_start": e.emissions_period_start.isoformat(),
                "emissions_period_end": e.emissions_period_end.isoformat(),
                "asset_scope1_tco2e": None if direct else s1,
                "asset_scope2_tco2e": None if direct else s2,
                "method_inputs": e.emissions.model_dump(mode="json"),
                "scope3_inputs": e.scope3.model_dump(mode="json") if e.scope3 else None,
                "data_quality_score": score,
                "scope3_data_quality_score": score3,
                **values,
                "sovereign": sovereign,
                "warnings": warnings,
                "methodology_reference": methodology_reference(e.asset_class),
                "trace": [
                    f"Outstanding normalized: {amount:.12g} {p.currency}; "
                    f"FX date {p.reporting_date}",
                    (
                        f"Denominator: {e.valuation.value():.12g} {e.valuation.currency}; "
                        f"basis {e.valuation.basis}; date {e.valuation.as_of}; "
                        f"source {e.valuation.source}"
                        if e.valuation
                        else f"No denominator: {e.missing_valuation_reason}"
                    ),
                    (
                        "Direct financed economic estimate; no invented attribution ratio"
                        if direct
                        else f"Financed emissions = attribution {ratio:.12g} × asset emissions"
                    ),
                    f"Scope 1/2 method {e.emissions.method}, derived quality {score}; "
                    f"emissions year {e.emissions_year}",
                ],
            }
        )
    actual_outstanding = sum(g["outstanding_amount"] for g in groups.values())
    included = sum(g["included_outstanding"] for g in groups.values())
    covered3 = sum(g["scope3_outstanding"] for g in groups.values())
    for g in groups.values():
        g["coverage"] = (
            g["included_outstanding"] / g["outstanding_amount"] if g["outstanding_amount"] else None
        )
        g["weighted_data_quality_score"] = (
            g.pop("quality_numerator") / g["included_outstanding"]
            if g["included_outstanding"]
            else None
        )
        g["weighted_scope3_data_quality_score"] = (
            g.pop("scope3_quality_numerator") / g["scope3_outstanding"]
            if g["scope3_outstanding"]
            else None
        )
    for g in groups.values():
        g.pop("quality_numerator", None)
        g.pop("scope3_quality_numerator", None)
    totals = {
        f"financed_scope{s}_tco2e": sum(line[f"financed_scope{s}_tco2e"] or 0 for line in lines)
        for s in (1, 2, 3)
    }
    if not included:
        issues.append(
            {
                "code": "no-positive-included-exposure",
                "exposure_id": "",
                "detail": "No positive included balance; quality/coverage may be undefined",
            }
        )
    return {
        "schema_version": 2,
        "standard_edition": EDITION,
        "standard_sha256": STANDARD_SHA256,
        "name": p.name,
        "reporting_year": p.reporting_date.year,
        "reporting_date": p.reporting_date.isoformat(),
        "currency": p.currency,
        "outstanding_amount": actual_outstanding,
        "declared_total_portfolio_outstanding": p.total_portfolio_outstanding,
        "reconciliation_difference": p.total_portfolio_outstanding - actual_outstanding,
        "included_outstanding_amount": included,
        "excluded_outstanding_amount": sum(e["outstanding_amount"] for e in exclusions),
        "coverage": included / actual_outstanding if actual_outstanding else None,
        "scope3_coverage": covered3 / actual_outstanding if actual_outstanding else None,
        "weighted_data_quality_score": sum(
            line["outstanding_amount"] * line["data_quality_score"] for line in lines
        )
        / included
        if included
        else None,
        "weighted_scope3_data_quality_score": sum(
            line["outstanding_amount"] * line["scope3_data_quality_score"]
            for line in lines
            if line["scope3_data_quality_score"] is not None
        )
        / covered3
        if covered3
        else None,
        **totals,
        "total_financed_tco2e": sum(totals.values()),
        "by_asset_class": groups,
        "lines": lines,
        "exclusions": exclusions,
        "issues": issues,
        "calculation_complete": not issues,
        "filing_compliant": False,
        "methodology_coverage": coverage_matrix(),
        "basis": "PCAF Part A 2025 versioned methods, explicit evidence and FX snapshots. "
        "Quality describes supplied evidence, not independent assurance. "
        "Sovereigns overlap corporates. "
        "Unsupported methods/exclusions disclosed; not certification or full-standard compliance.",
    }


def methodology_reference(asset: AssetClass) -> str:
    chapter = {
        AssetClass.LISTED: "5.1 / Table 5.1-2",
        AssetClass.BUSINESS: "5.2 / Table 5.2-1",
        AssetClass.PROJECT: "5.3 / Table 5.3-1",
        AssetClass.CRE: "5.4 / Table 5.4-1",
        AssetClass.MORTGAGE: "5.5 / Table 5.5-1",
        AssetClass.VEHICLE: "5.6 / Table 5.6-1",
        AssetClass.SOVEREIGN: "5.9 / Table 5.9-6",
    }[asset]
    return f"{EDITION}; {chapter}; {STANDARD_URL}"


def coverage_matrix() -> dict[str, Any]:
    corporate = [
        "reported",
        "physical_energy",
        "physical_production",
        "economic_revenue",
        "economic_assets",
        "economic_turnover",
    ]
    building = [
        "building_energy",
        "building_energy_label",
        "building_statistical_area",
        "building_average",
    ]
    return {
        "standard_edition": EDITION,
        "standard_url": STANDARD_URL,
        "standard_sha256": STANDARD_SHA256,
        "methods": {
            AssetClass.LISTED: corporate,
            AssetClass.BUSINESS: corporate,
            AssetClass.PROJECT: corporate,
            AssetClass.CRE: building,
            AssetClass.MORTGAGE: building,
            AssetClass.VEHICLE: ["vehicle_fuel", "vehicle_distance"],
            AssetClass.SOVEREIGN: ["reported"],
        },
        "unsupported_asset_classes": sorted(NEW_CLASSES),
        "unsupported": [
            "sovereign physical/economic estimation",
            "Scope 3 physical estimates",
            "Scope 3 direct asset/turnover proxies",
            "automatic proxy selection",
            "embodied/construction emissions",
            "undrawn commitments",
            "inflation adjustments/fluctuation analysis",
            "automatic inference of original frozen property baselines from legacy data",
        ],
        "legacy": "Unversioned portfolios are legacy arithmetic, not v2 evidence.",
    }


def templates() -> dict[str, Any]:
    """Synthetic examples only; never official factor or customer evidence."""
    data: dict[str, Any] = json.loads(
        (Path(__file__).parent.parent / "pcaf_templates.json").read_text()
    )
    return data
