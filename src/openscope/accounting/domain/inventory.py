"""Aggregation of results into a GHG inventory.

Scope 2 follows the GHG Protocol *dual reporting* requirement: location-based and
market-based totals are computed separately and never summed together. The same
kWh will usually appear twice in the input (once per method).
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from openscope.accounting.domain import quality
from openscope.accounting.domain.models import EmissionResult
from openscope.factors.domain.models import FactorStatus
from openscope.shared import units
from openscope.shared.errors import OpenScopeError
from openscope.shared.reporting import Scope, Scope2Method, Scope3Category

__all__ = ["Inventory"]


class Inventory:
    """Aggregate explicit result values using the existing dual-reporting policy.

    The result list is materialized once; result objects are retained by reference.
    Market-based headline totals include location-based fallback for sites without
    market-based lines. This mutable view is not an immutable disclosure snapshot.

    Attributes:
        results: Input-order result references used by every aggregation.
    """

    def __init__(self, results: Iterable[EmissionResult]) -> None:
        """Materialize an iterable without copying or recalculating its results.

        Args:
            results: Explicit calculated lines, consumed once in input order.
        """
        self.results = list(results)

    # -- scope totals -------------------------------------------------------------
    def _sum(self, rs: Iterable[EmissionResult]) -> float:
        return sum(r.co2e_kg for r in rs) / 1000  # tonnes

    def scope1_t(self) -> float:
        """Return Scope 1 emissions in metric tonnes of CO2e."""
        return self._sum(r for r in self.results if r.scope == Scope.SCOPE_1)

    def _scope2(self, method: Scope2Method) -> list[EmissionResult]:
        return [r for r in self.results if r.scope == Scope.SCOPE_2 and r.scope2_method == method]

    def scope2_market_fallback_sites(self) -> list[str]:
        """Return location-only sites using grid-average market fallback.

        Per the GHG Protocol Scope 2 Guidance hierarchy, when no contractual
        instrument, supplier-specific or residual-mix factor is available, the
        location-based factor is used for the market-based figure.

        Returns:
            Sorted site labels, with missing names represented as ``(no site)``.
        """
        mb_sites = {r.site for r in self._scope2(Scope2Method.MARKET_BASED)}
        lb_sites = {r.site for r in self._scope2(Scope2Method.LOCATION_BASED)}
        return sorted(s or "(no site)" for s in lb_sites - mb_sites)

    def scope2_coverage_gaps(self) -> list[str]:
        """Flag incomplete dual reporting without guessing meter or period allocation.

        Equality of site energy is necessary, not proof of matching contractual
        boundaries. Location-only sites use the existing grid fallback and are
        not gaps. Explicit energy takes precedence over quantity conversion.

        Returns:
            Sorted paired-site labels with unknown or unequal energy totals.
        """
        totals: dict[tuple[str | None, Scope2Method | None], float] = defaultdict(float)
        unknown: set[str | None] = set()
        for r in self.results:
            if r.scope != Scope.SCOPE_2:
                continue
            try:
                energy = (
                    r.energy_kwh
                    if r.energy_kwh is not None
                    else units.convert(r.quantity, r.unit, "kWh")
                )
            except OpenScopeError:
                unknown.add(r.site)
                continue
            totals[r.site, r.scope2_method] += energy
        sites = {r.site for r in self._scope2(Scope2Method.LOCATION_BASED)} & {
            r.site for r in self._scope2(Scope2Method.MARKET_BASED)
        }
        return sorted(
            site or "(no site)"
            for site in sites
            if site in unknown
            or not math.isclose(
                totals[site, Scope2Method.LOCATION_BASED],
                totals[site, Scope2Method.MARKET_BASED],
                rel_tol=1e-6,
                abs_tol=1e-6,
            )
        )

    def _scope2_market_results(self) -> list[EmissionResult]:
        mb = self._scope2(Scope2Method.MARKET_BASED)
        mb_sites = {r.site for r in mb}
        fallback = [r for r in self._scope2(Scope2Method.LOCATION_BASED) if r.site not in mb_sites]
        return mb + fallback

    def scope2_t(self, method: Scope2Method = Scope2Method.LOCATION_BASED) -> float:
        """Return one Scope 2 method total, never the sum of both methods.

        Args:
            method: Reporting method; defaults to location-based. Market-based
                includes grid-average fallback for sites without market lines.

        Returns:
            Emissions in metric tonnes of CO2e.
        """
        if method == Scope2Method.MARKET_BASED:
            return self._sum(self._scope2_market_results())
        return self._sum(self._scope2(method))

    def has_market_based(self) -> bool:
        """Return whether any input line declares a market-based Scope 2 method."""
        return any(r.scope2_method == Scope2Method.MARKET_BASED for r in self.results)

    def scope3_t(self) -> float:
        """Return Scope 3 emissions in metric tonnes of CO2e."""
        return self._sum(r for r in self.results if r.scope == Scope.SCOPE_3)

    def scope3_by_category_t(self) -> dict[Scope3Category, float]:
        """Return ascending-category Scope 3 tonnes, excluding unassigned categories."""
        out: dict[Scope3Category, float] = defaultdict(float)
        for r in self.results:
            if r.scope == Scope.SCOPE_3 and r.scope3_category is not None:
                out[r.scope3_category] += r.co2e_kg / 1000
        return dict(sorted(out.items()))

    def total_t(self, scope2_method: Scope2Method = Scope2Method.MARKET_BASED) -> float:
        """Return Scope 1, one Scope 2 method, and Scope 3 tonnes of CO2e.

        Args:
            scope2_method: Defaults to market-based, including site fallback.

        Returns:
            Combined tonnes of CO2e without summing both Scope 2 methods.
        """
        return self.scope1_t() + self.scope2_t(scope2_method) + self.scope3_t()

    # -- analysis -----------------------------------------------------------------
    def headline_results(self) -> list[EmissionResult]:
        """Return headline-total result references without Scope 2 double counting.

        Returns:
            Non-Scope-2 lines, then market-based lines and location-only fallback
            lines, preserving order within each group.
        """
        return [r for r in self.results if r.scope != Scope.SCOPE_2] + self._scope2_market_results()

    def hotspots(self, n: int = 10) -> list[EmissionResult]:
        """Return the largest headline contributors, retaining input order on ties.

        Args:
            n: Existing Python slice limit; zero is empty, negative excludes tail.

        Returns:
            Descending-CO2e references to headline results, limited by n.
        """
        return sorted(self.headline_results(), key=lambda r: r.co2e_kg, reverse=True)[:n]

    def data_quality(self) -> float | None:
        """Return headline CO2e-weighted quality, or None for a nonpositive total.

        This existing generic score is not a PCAF asset-specific score or assurance.
        """
        return quality.weighted_score(self.headline_results())

    def illustrative_share(self) -> float:
        """Return the illustrative-factor fraction of headline CO2e, or zero at zero.

        Illustrative emissions must not be treated as disclosure-ready. This
        ratio preserves existing signed-result behavior; it is not a readiness
        assessment or a coverage-completeness check.
        """
        rs = self.headline_results()
        total = sum(r.co2e_kg for r in rs)
        illus = sum(r.co2e_kg for r in rs if r.factor_status == FactorStatus.ILLUSTRATIVE)
        return illus / total if total else 0.0

    def summary(self) -> dict[str, Any]:
        """Return the existing rounded inventory summary with unchanged field names.

        Returns:
            Scope/method/category totals in tonnes, market-based headline total,
            fallback sites, generic quality, illustrative share and input count.
        """
        return {
            "scope1_tco2e": round(self.scope1_t(), 3),
            "scope2_location_tco2e": round(self.scope2_t(Scope2Method.LOCATION_BASED), 3),
            "scope2_market_tco2e": round(self.scope2_t(Scope2Method.MARKET_BASED), 3),
            "scope2_market_fallback_sites": self.scope2_market_fallback_sites(),
            "scope3_tco2e": round(self.scope3_t(), 3),
            "scope3_by_category_tco2e": {
                f"{c.value}. {c.label}": round(v, 3) for c, v in self.scope3_by_category_t().items()
            },
            "total_tco2e": round(self.total_t(), 3),
            "data_quality_score": self.data_quality(),
            "illustrative_factor_share": round(self.illustrative_share(), 4),
            "line_items": len(self.results),
        }
