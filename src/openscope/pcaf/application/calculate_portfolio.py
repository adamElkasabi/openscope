"""Portfolio perimeter, aggregate/weighted-quality assembly and existing result contract."""

from __future__ import annotations

from typing import Any

from openscope.pcaf.application.calculate_exposure import calculate_exposure
from openscope.pcaf.domain.coverage import (
    EDITION,
    STANDARD_SHA256,
    coverage_matrix,
)
from openscope.pcaf.schemas.v2 import (
    Excluded,
    Portfolio,
)


def calculate(p: Portfolio) -> dict[str, Any]:
    """Calculate the existing v2 perimeter, ordered lines, aggregates and disclosure result."""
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
        line, line_issues = calculate_exposure(e, p, amount)
        issues.extend(line_issues)
        if line["scope3_data_quality_score"] is not None:
            group["scope3_outstanding"] += amount
            group["scope3_quality_numerator"] += amount * line["scope3_data_quality_score"]
        for key in ("financed_scope1_tco2e", "financed_scope2_tco2e", "financed_scope3_tco2e"):
            group[key] += line[key] or 0
        group["quality_numerator"] += amount * line["data_quality_score"]
        lines.append(line)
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
