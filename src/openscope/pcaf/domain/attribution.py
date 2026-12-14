"""Existing uncapped attribution and separately disclosed sovereign arithmetic.

Already validated asset/method eligibility stays with the versioned schemas.
Explicit converted denominators are supplied by the caller; no lookup or I/O occurs.
"""

from openscope.pcaf.domain.valuation import ValuationInputs


def attribution_factor(
    amount: float,
    *,
    valuation: ValuationInputs | None,
    converted_denominator: float | None,
    reporting_year: int,
    corporate: bool,
    unlisted_equity: bool,
    direct: bool,
) -> tuple[float | None, list[str]]:
    """Return the original ratio and ordered warnings for the validated asset/method.

    The caller explicitly identifies corporate assets and unlisted-equity
    investments using its existing parsed types. Missing values are not inferred:
    direct economic methods retain None, while the existing unknown-vehicle
    origination branch retains zero or conservative 100 percent attribution.
    Ratios above one are disclosed and never silently capped.
    """
    warnings = []
    if valuation:
        assert converted_denominator is not None
        ratio: float | None = amount / converted_denominator
        # Negative book equity is zero, not deducted from debt (standard fn 42/75).
        if (valuation.equity or 0) < 0:
            warnings.append("Negative equity set to zero in the denominator")
            if unlisted_equity:
                ratio = 0.0
                warnings.append("No emissions attributed to negative-equity equity investment")
        if valuation.as_of.year != reporting_year and corporate:
            warnings.append(
                "Financial valuation predates reporting year; review latest availability"
            )
        if valuation.basis == "latest_property_value_frozen":
            warnings.append("Fallback property value must remain frozen across future snapshots")
        if valuation.fallback_reason:
            warnings.append(f"Valuation fallback: {valuation.fallback_reason}")
    elif direct:
        ratio = None
    else:
        ratio = 0.0 if amount == 0 else 1.0
        warnings.append("Unknown vehicle origination value: conservative 100% attribution")
    if ratio is not None and ratio > 1:
        warnings.append("Attribution exceeds 100%; not silently capped; review financial inputs")
    return ratio, warnings


def finance_scope3(ratio: float | None, emissions: float) -> float:
    """Attribute known Scope 3, preserving the original missing-denominator error.

    Raises:
        ValueError: If a direct proxy has no known valuation ratio.
    """
    if ratio is None:
        raise ValueError("Scope 3 attribution requires a known valuation denominator")
    return ratio * emissions


def sovereign_supplementary_values(
    ratio: float | None,
    scope1: float,
    *,
    lulucf_net_tco2e: float | None,
    consumption_tco2e: float | None,
) -> tuple[float | None, float | None]:
    """Keep supplementary sovereign values separate from gross/core financed totals."""
    return (
        (ratio or 0) * (scope1 + lulucf_net_tco2e) if lulucf_net_tco2e is not None else None,
        (ratio or 0) * consumption_tco2e if consumption_tco2e is not None else None,
    )


def finance_scopes(
    scope1: float, scope2: float, *, ratio: float | None, direct: bool
) -> tuple[float, float]:
    """Apply the original direct or ratio-based multiplier without inventing a ratio."""
    multiplier = 1.0 if direct else (ratio or 0)
    return multiplier * scope1, multiplier * scope2
