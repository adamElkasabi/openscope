"""Single-exposure calculation, disclosure boundaries, warnings and trace assembly."""

from __future__ import annotations

from typing import Any

from openscope.pcaf.application.method_values import method_values
from openscope.pcaf.domain.attribution import (
    attribution_factor,
    finance_scope3,
    finance_scopes,
    sovereign_supplementary_values,
)
from openscope.pcaf.domain.coverage import (
    methodology_reference,
)
from openscope.pcaf.domain.estimation import (
    scope3_values,
)
from openscope.pcaf.schemas.v2 import (
    CORPORATE,
    Company,
    Included,
    Portfolio,
    Sovereign,
    factor_years,
)


def calculate_exposure(
    e: Included, p: Portfolio, amount: float
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Assemble one existing included line and its ordered issues without persistence."""
    issues: list[dict[str, str]] = []
    s1, s2, score, direct = method_values(e, p)
    ratio, warnings = attribution_factor(
        amount,
        valuation=e.valuation,
        converted_denominator=e.valuation.value() * p.rate(e.valuation.currency)
        if e.valuation
        else None,
        reporting_year=p.reporting_date.year,
        corporate=e.asset_class in CORPORATE,
        unlisted_equity=isinstance(e.asset, Company) and e.asset.instrument == "unlisted_equity",
        direct=direct,
    )
    if ratio is not None and ratio > 1:
        issues.append({"code": "attribution-over-one", "exposure_id": e.id, "detail": warnings[-1]})
    financed1, financed2 = finance_scopes(s1, s2, ratio=ratio, direct=direct)
    financed3 = None
    score3 = None
    if e.scope3:
        m3 = e.scope3
        converted_revenue = None
        if m3.method != "reported":
            assert m3.revenue is not None and m3.factor_currency is not None
            converted_revenue = p.converted(m3.revenue, m3.factor_currency)
        emissions3, score3 = scope3_values(
            m3.method,
            tco2e=m3.tco2e,
            verified=m3.verified,
            converted_revenue=converted_revenue,
            tco2e_per_currency=m3.tco2e_per_currency,
        )
        financed3 = finance_scope3(ratio, emissions3)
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
        "financed_scope1_tco2e": financed1,
        "financed_scope2_tco2e": financed2,
        "financed_scope3_tco2e": financed3,
    }
    sovereign = None
    if isinstance(e.asset, Sovereign):
        lulucf, consumption = sovereign_supplementary_values(
            ratio,
            s1,
            lulucf_net_tco2e=e.asset.lulucf_net_tco2e,
            consumption_tco2e=e.asset.consumption_tco2e,
        )
        sovereign = {
            "boundary": e.asset.boundary,
            "financed_scope1_including_lulucf_tco2e": lulucf,
            "financed_consumption_tco2e": consumption,
        }
        if e.asset.gdp_year != p.reporting_date.year:
            warnings.append("PPP GDP year differs from reporting year")
        warnings.append("Sovereign emissions overlap other asset classes; disclose separately")
    return (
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
                f"Outstanding normalized: {amount:.12g} {p.currency}; FX date {p.reporting_date}",
                f"Denominator: {e.valuation.value():.12g} {e.valuation.currency}; "
                f"basis {e.valuation.basis}; date {e.valuation.as_of}; "
                f"source {e.valuation.source}"
                if e.valuation
                else f"No denominator: {e.missing_valuation_reason}",
                "Direct financed economic estimate; no invented attribution ratio"
                if direct
                else f"Financed emissions = attribution {ratio:.12g} × asset emissions",
                f"Scope 1/2 method {e.emissions.method}, derived quality {score}; "
                f"emissions year {e.emissions_year}",
            ],
        },
        issues,
    )
