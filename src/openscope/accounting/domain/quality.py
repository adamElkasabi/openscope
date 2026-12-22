"""Data-quality scoring.

The existing generic inventory indicator ranges from 1 (best) to 5 (worst), starting
from the calculation method with explicit provenance/age penalties. It is not an
asset-specific PCAF quality score or an independent assurance assessment.
"""

from __future__ import annotations

from collections.abc import Iterable

from openscope.accounting.domain.models import EmissionResult
from openscope.factors.domain.models import EmissionFactor, FactorStatus
from openscope.shared.reporting import CalculationMethod

__all__ = ["score", "weighted_score"]

_METHOD_BASE_SCORE: dict[CalculationMethod, int] = {
    CalculationMethod.SUPPLIER_SPECIFIC: 1,
    CalculationMethod.HYBRID: 2,
    CalculationMethod.AVERAGE_DATA: 3,
    CalculationMethod.SPEND_BASED: 4,
    CalculationMethod.ESTIMATED: 5,
}


def score(
    method: CalculationMethod, factor: EmissionFactor, reporting_year: int | None = None
) -> int:
    """Score a single calculation.

    Penalties (+1 each, capped at 5):
    * the factor is illustrative (not a citable source),
    * the factor is more than 5 years older than the reporting year (temporal representativeness).

    Args:
        method: Existing calculation-method quality category.
        factor: Factor supplying provenance status and optional publication year.
        reporting_year: Explicit reporting year used for the age penalty. Missing
            years do not cause inferred penalties; activity dates are not used here.

    Returns:
        The method base plus applicable penalties, capped at five.
    """
    s = _METHOD_BASE_SCORE[method]
    if factor.status == FactorStatus.ILLUSTRATIVE:
        s += 1
    if reporting_year and factor.year and reporting_year - factor.year > 5:
        s += 1
    return min(s, 5)


def weighted_score(results: Iterable[EmissionResult]) -> float | None:
    """Compute an emissions-weighted quality indicator, rounded to two decimals.

    Args:
        results: Results selected by the caller, consumed once in the given order.
            Inventory callers supply headline results to avoid Scope 2 duplication;
            this function does not select a reporting boundary or deduplicate data.

    Returns:
        Weighted score for a positive total CO2e, or None for a zero/nonpositive
        total, including empty input. Existing signed weighting is preserved.
    """
    total = weighted = 0.0
    for r in results:
        total += r.co2e_kg
        weighted += r.co2e_kg * r.data_quality_score
    return round(weighted / total, 2) if total > 0 else None
