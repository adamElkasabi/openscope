"""Basis-of-preparation text from calculation metadata, without file or export I/O."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence

from openscope.accounting.domain.models import EmissionResult
from openscope.reporting.domain.models import Framework, Period


def basis_of_preparation(
    period: Period, framework: Framework, period_grid: bool = False
) -> list[str]:
    """Describe existing sources, methods, GWP, quality and framework boundaries."""
    inv = period.inventory
    results: Sequence[EmissionResult] = inv.headline_results()
    total = sum(r.co2e_kg for r in results) or 1.0
    by_source: dict[str, float] = defaultdict(float)
    methods: dict[str, float] = defaultdict(float)
    for r in results:
        by_source[r.factor_source] += r.co2e_kg
        methods[r.method.value.replace("_", "-")] += r.co2e_kg

    def share(v: float) -> str:
        return "<1%" if v / total < 0.005 else f"{v / total:.0%}"

    ranked = sorted(by_source.items(), key=lambda kv: -kv[1])
    sources = "; ".join(f"{s} ({share(v)})" for s, v in ranked)
    method_mix = ", ".join(
        f"{m} {share(v)}" for m, v in sorted(methods.items(), key=lambda kv: -kv[1])
    )
    dq = inv.data_quality()
    paras = [
        "Emissions are calculated with the GHG Protocol Corporate Standard, Scope 2 Guidance "
        "and Corporate Value Chain (Scope 3) Standard, using openscope. Every figure is traceable "
        "to activity data, an emission factor, unit conversion and GWP.",
        f"Global warming potentials: IPCC {period.gwp_set or 'as set per factor'} 100-year values.",
        f"Emission factor sources (share of emissions): {sources}.",
        f"Calculation methods (share of emissions): {method_mix}.",
        "Scope 2 is reported location-based and market-based. Market-based figures use "
        "contractual instruments where held"
        + (
            f"; grid-average factors are used for {', '.join(fallback)}."
            if (fallback := inv.scope2_market_fallback_sites())
            else "."
        ),
    ]
    if dq is not None:
        paras.append(
            f"Emissions-weighted data quality score: {dq:.1f} (1 = supplier-specific, "
            "5 = estimated)."
        )
    if framework == Framework.ESRS:
        paras.append(
            "Energy consumption (E1-5) covers own operations (Scope 1 fuels, Scope 2 purchased "
            "electricity and heat) using net calorific values derived from the emission factor "
            "dataset. Purchased electricity is counted once per site; the renewable share counts "
            "electricity backed by energy attribute certificates. Other purchased electricity is "
            "split using the generation mix published with the market-based factor (a residual "
            "mix)"
            + (", then the stated supplier or grid mix" if period_grid else "")
            + ", then the mix published with the location-based factor (a production mix); "
            "any remainder is reported as undetermined."
        )
    if framework == Framework.ISSB:
        paras.append(
            "IFRS S2 §29(a)(v): information about contractual instruments that inform the "
            "market-based Scope 2 figure is given in the Scope 2 rows."
        )
    return paras
