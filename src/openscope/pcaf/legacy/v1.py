"""Historical v1 calculation, preserved separately from evidence-bearing v2 methods."""

from typing import Any

from openscope.pcaf.domain.models import AssetClass
from openscope.pcaf.schemas.v1 import Portfolio

__all__ = ["calculate"]


def calculate(portfolio: Portfolio) -> dict[str, Any]:
    """Calculate original v1 supplied-emissions attribution without upgrading inputs.

    Args:
        portfolio: Validated historical v1 portfolio.

    Returns:
        Original mutable result mapping, explicitly marked as legacy arithmetic.
    """
    lines: list[dict[str, Any]] = []
    for e in portfolio.exposures:
        ratio = min(e.outstanding_amount / e.denominator_amount, 1.0)
        warnings = []
        if e.scope3_tco2e is None:
            warnings.append("Scope 3 missing; not treated as measured zero")
        if e.emissions_year != portfolio.reporting_year:
            warnings.append("Emissions year differs from reporting year")
        if e.asset_class == AssetClass.SOVEREIGN:
            warnings.append(
                "Supply production-based sovereign emissions excluding LULUCF; "
                "consumption-based and LULUCF disclosures are not included"
            )
        lines.append(
            {
                "id": e.id,
                "name": e.name,
                "asset_class": e.asset_class.value,
                "attribution_factor": ratio,
                "financed_scope1_tco2e": ratio * e.scope1_tco2e,
                "financed_scope2_tco2e": ratio * e.scope2_tco2e,
                "financed_scope3_tco2e": (
                    ratio * e.scope3_tco2e if e.scope3_tco2e is not None else None
                ),
                "data_quality_score": e.data_quality_score,
                "warnings": warnings,
                "trace": [
                    f"{e.outstanding_amount} {portfolio.currency} / "
                    f"{e.denominator_type} {e.denominator_amount} = {ratio:.12g} (cap 1)",
                    "Financed emissions = attribution factor × supplied tCO2e",
                    f"Source: {e.source}; emissions year: {e.emissions_year}",
                ],
            }
        )
    outstanding = sum(e.outstanding_amount for e in portfolio.exposures)
    totals = {
        f"financed_scope{s}_tco2e": sum(line[f"financed_scope{s}_tco2e"] or 0 for line in lines)
        for s in (1, 2, 3)
    }
    return {
        "name": portfolio.name,
        "reporting_year": portfolio.reporting_year,
        "currency": portfolio.currency,
        "outstanding_amount": outstanding,
        **totals,
        "total_financed_tco2e": sum(totals.values()),
        "scope3_coverage": sum(
            e.outstanding_amount for e in portfolio.exposures if e.scope3_tco2e is not None
        )
        / outstanding
        if outstanding
        else None,
        "weighted_data_quality_score": sum(
            e.outstanding_amount * e.data_quality_score for e in portfolio.exposures
        )
        / outstanding
        if outstanding
        else None,
        "lines": lines,
        "schema_version": 1,
        "calculation_complete": False,
        "filing_compliant": False,
        "migration_required": (
            "Legacy arithmetic only; supply dates, currencies, evidence and methods in schema v2."
        ),
        "basis": "LEGACY (unversioned): PCAF attribution; supplied emissions "
        "and user-assessed quality. "
        "Scope 3 totals cover supplied values only. Not a certification.",
    }
