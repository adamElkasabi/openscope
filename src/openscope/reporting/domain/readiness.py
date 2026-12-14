"""Pure disclosure readiness policies with stable severity and message ordering.

These checks describe the existing supported boundaries, not filing compliance.
The report builder separately appends comparative energy checks in period order.
"""

from __future__ import annotations

import re
from collections import defaultdict

from openscope.accounting.domain.energy import GridMix, biogenic_t, energy_mix
from openscope.accounting.domain.inventory import Inventory
from openscope.reporting.domain.models import Framework, Period
from openscope.shared.reporting import CalculationMethod, EnergySource, Scope, Scope3Category
from openscope.shared.validation import Check, Level

_YEAR = re.compile(r"\b(?:19|20)\d\d\b")


def _editions(inv: Inventory) -> dict[str, set[str]]:
    """Factor sources by family (the name without years) -> the years used."""
    out: dict[str, set[str]] = defaultdict(set)
    for r in inv.headline_results():
        years = _YEAR.findall(r.factor_source)
        if years:
            out[" ".join(_YEAR.sub("", r.factor_source).split())].update(years)
    return out


def _edition_changes(prior: Inventory, current: Inventory) -> str:
    before, now = _editions(prior), _editions(current)
    changes = [
        f"{family}: {', '.join(sorted(before[family]))} → {', '.join(sorted(now[family]))}"
        for family in sorted(before.keys() & now.keys())
        if before[family] != now[family]
    ]
    return "; ".join(changes)


def _cat3_checks(inv: Inventory) -> list[Check]:
    cat3 = [r for r in inv.results if r.scope3_category == Scope3Category.FUEL_AND_ENERGY_RELATED]
    derived = [r for r in cat3 if r.derived_from]
    energy = [
        r
        for r in inv.results
        if r.scope != Scope.SCOPE_3 and r.energy_source not in (None, EnergySource.NON_ENERGY)
    ]
    if derived:
        t = sum(r.co2e_kg for r in derived) / 1000
        sources = len({r.derived_from for r in derived})
        return [
            Check(
                Level.INFO,
                "cat3-derived",
                f"{len(derived)} Scope 3 Category 3 lines ({t:,.1f} tCO2e) were derived from "
                f"{sources} Scope 1/2 lines: well-to-tank emissions of fuels and electricity, "
                "and transmission and distribution losses. Each line's trace names its source.",
            )
        ]
    if energy and not cat3:
        return [
            Check(
                Level.WARNING,
                "cat3-missing",
                "The inventory has Scope 1/2 fuel and energy lines but no Scope 3 Category 3 "
                "(fuel- and energy-related activities). Recalculate with Category 3 derivation "
                "on, or add well-to-tank and transmission-loss lines.",
            )
        ]
    return []


def readiness_checks(
    framework: Framework,
    period: Period,
    *,
    errors: int,
    net_revenue: float | None,
    ets_share: float | None,
    prior: Period | None,
    grid_mix: GridMix | None = None,
) -> list[Check]:
    """Return current-period checks, stably ordered by existing severity policy."""
    inv = period.inventory
    checks: list[Check] = []
    share = inv.illustrative_share()
    if share > 0:
        checks.append(
            Check(
                Level.BLOCKER,
                "illustrative-factors",
                f"{share:.0%} of emissions use illustrative (placeholder) factors.",
            )
        )
    if errors:
        checks.append(
            Check(
                Level.BLOCKER,
                "calculation-errors",
                f"{errors} activity lines could not be calculated, so the totals are incomplete.",
            )
        )
    if period.gwp_set and period.gwp_set != "AR6":
        checks.append(
            Check(
                Level.WARNING,
                "gwp-version",
                f"Calculated with {period.gwp_set} GWPs. ESRS and IFRS S2 expect the latest "
                "IPCC 100-year GWPs (AR6); recalculate or explain the choice.",
            )
        )
    for site in inv.scope2_coverage_gaps():
        checks.append(
            Check(
                Level.BLOCKER,
                "scope2-coverage-gap",
                f"Scope 2 energy boundaries differ or cannot be verified at {site}. "
                "Complete the market-based residual coverage; site-only fallback is not a "
                "meter/period allocation method.",
            )
        )
    fallback = inv.scope2_market_fallback_sites()
    if fallback:
        checks.append(
            Check(
                Level.WARNING,
                "scope2-market-fallback",
                "Market-based Scope 2 uses grid-average factors for "
                f"{', '.join(fallback)} (no contractual instruments or residual mix).",
            )
        )
    if not any(r.scope == Scope.SCOPE_2 for r in inv.results):
        checks.append(Check(Level.WARNING, "no-scope2", "No Scope 2 emissions in the inventory."))
    present = set(inv.scope3_by_category_t())
    missing = [c for c in Scope3Category if c not in present]
    if missing:
        names = ", ".join(f"{int(c)}. {c.label}" for c in missing)
        checks.append(
            Check(
                Level.INFO,
                "scope3-categories",
                f"Scope 3 categories not reported: {names}. Explain why each is not significant "
                "or not applicable.",
            )
        )
    spend = sum(r.co2e_kg for r in inv.results if r.method == CalculationMethod.SPEND_BASED)
    total = sum(r.co2e_kg for r in inv.headline_results()) or 1.0
    if spend / total > 0.5:
        checks.append(
            Check(
                Level.INFO,
                "spend-based-share",
                f"{spend / total:.0%} of emissions are spend-based estimates; disclose the method "
                "and plan to replace them with supplier-specific data.",
            )
        )
    if net_revenue is None and framework == Framework.ESRS:
        checks.append(
            Check(
                Level.WARNING,
                "net-revenue",
                "Net revenue not provided, so GHG intensity (E1-6 §53) is not calculated.",
            )
        )
    if ets_share is None and framework == Framework.ESRS and inv.scope1_t() > 0:
        checks.append(
            Check(
                Level.INFO,
                "ets-share",
                "Share of Scope 1 from regulated emission trading schemes (E1-6 §48(b)) not "
                "provided; enter 0 % if no installation is covered.",
            )
        )
    if prior is None:
        checks.append(
            Check(
                Level.INFO,
                "comparatives",
                "No prior-year inventory selected; comparative figures are left blank.",
            )
        )
    elif changed := _edition_changes(prior.inventory, inv):
        checks.append(
            Check(
                Level.INFO,
                "factor-editions",
                f"The comparative year uses different factor editions ({changed}). Part of the "
                "change against the prior year comes from updated factors and methods, not "
                "activity, so explain significant effects.",
            )
        )
    checks.extend(_cat3_checks(inv))
    biogenic = sum(biogenic_t(inv, s) for s in Scope)
    checks.append(
        Check(
            Level.INFO,
            "biogenic-co2",
            f"Biogenic CO2 of {biogenic:,.1f} t is reported outside the scopes. It is calculated "
            "only where the factor dataset publishes it (DESNZ outside-of-scopes factors)."
            if biogenic
            else "No biogenic CO2 found: none of the factors used publish a biogenic CO2 "
            "component. Check whether biomass or biofuels are used.",
        )
    )
    if framework == Framework.ESRS:
        checks.extend(energy_checks(period, grid_mix))
    order = {Level.BLOCKER: 0, Level.WARNING: 1, Level.INFO: 2}
    return sorted(checks, key=lambda c: order[c.level])


def energy_checks(period: Period, grid_mix: GridMix | None = None) -> list[Check]:
    """Return existing energy completeness/mix checks with a period label."""
    checks: list[Check] = []
    m = energy_mix(period.inventory, grid_mix)
    if m.electricity_undetermined > 0:
        checks.append(
            Check(
                Level.WARNING,
                "energy-mix",
                f"{m.electricity_undetermined:,.0f} MWh of purchased electricity is not "
                "covered by renewable certificates and has no fossil / nuclear / renewable "
                "split, which E1-5 §37 requires. Use electricity factors that publish their "
                "generation mix (e.g. AIB residual mixes) or enter the supplier or grid mix. "
                "Source totals and renewable share are withheld, including from XBRL.",
            )
        )
    if m.mix_basis:
        used = "; ".join(f"{b}: {v:,.0f} MWh" for b, v in m.mix_basis.items())
        checks.append(
            Check(
                Level.INFO,
                "energy-mix-basis",
                f"Purchased electricity without certificates is split into fossil, nuclear "
                f"and renewable using {used}.",
            )
        )
    if m.heat:
        checks.append(
            Check(
                Level.WARNING,
                "energy-heat-mix",
                f"{m.heat:,.0f} MWh of purchased heat, steam or cooling has an undetermined "
                "source mix; obtain it from the supplier. Source totals and renewable share "
                "are withheld, including from XBRL.",
            )
        )
    if m.lines_without_energy:
        checks.append(
            Check(
                Level.WARNING,
                "energy-incomplete",
                f"{m.lines_without_energy} Scope 1/2 energy lines use factors without an "
                "energy content. E1-5 source components, totals, share and intensity are "
                "withheld, including from XBRL; known undetermined MWh remain diagnostic only.",
            )
        )
    checks.append(
        Check(
            Level.INFO,
            "self-generated-renewables",
            "Self-generated non-fuel renewable energy (E1-5 §37(c)(iii), e.g. on-site solar) "
            "is not tracked; add it if applicable.",
        )
    )
    return [
        Check(c.level, c.code, f"{period.year or 'Undated period'}: {c.message}") for c in checks
    ]
