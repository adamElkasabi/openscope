"""Pure preflight, exact numeric conversion and ordered XBRL fact planning.

No XML/ZIP parsing or rendering, file/network I/O, framework or adapter imports.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from decimal import Decimal, localcontext
from urllib.parse import urlsplit

from openscope.reporting.domain.models import Disclosure, Framework
from openscope.reporting.domain.xbrl_catalog import (
    BASE_AXIS,
    BASE_MEMBER,
    CURRENCIES,
    MAPPINGS,
    TAXONOMY_ID,
    require_taxonomy,
)


@dataclass(frozen=True)
class ExportContext:
    """An ordered context identity with a calendar year and explicit dimensions."""

    context_id: str
    year: int
    dimensions: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class InstancePlan:
    """Immutable serialization input preserving original context/fact/unit ordering."""

    contexts: tuple[ExportContext, ...]
    facts: tuple[tuple[str, str, str, int, str], ...]
    units: tuple[str, ...]
    revenue_currency: str | None


def _number(value: float, scale: str, decimals: int) -> str:
    if not math.isfinite(value):
        raise ValueError("XBRL facts must be finite")
    if value < 0:
        raise ValueError("Negative values are unsupported for these gross inventory metrics")
    with localcontext() as ctx:
        ctx.prec = 350
        return f"{Decimal(str(value)) * Decimal(scale):.{decimals}f}"


def _preflight(d: Disclosure, identifier: str, scheme: str, taxonomy_id: str) -> None:
    require_taxonomy(taxonomy_id)
    if not d.ready:
        raise ValueError("Disclosure has blocking issues; resolve them before XBRL export")
    if d.framework != Framework.ESRS:
        raise ValueError("XBRL export requires the ESRS framework")
    if not identifier.strip() or len(identifier) > 200 or any(ord(c) < 32 for c in identifier):
        raise ValueError(
            "A bounded nonblank entity identifier without control characters is required"
        )
    uri = urlsplit(scheme)
    if (
        uri.scheme not in {"http", "https"}
        or not uri.hostname
        or uri.username
        or re.search(r"\s", scheme)
        or len(scheme) > 500
    ):
        raise ValueError(
            "Entity identifier scheme must be an absolute HTTP(S) URI without credentials"
        )
    years = [d.reporting_year, d.prior_year, d.base_year]
    if not d.reporting_year or any(
        y is not None and (not isinstance(y, int) or isinstance(y, bool) or not 1 <= y <= 9999)
        for y in years
    ):
        raise ValueError("Reporting years must be valid calendar years")
    if d.prior_year is not None and d.prior_year >= d.reporting_year:
        raise ValueError("Prior reporting year must precede the current year")
    if d.base_year is not None and d.base_year > d.reporting_year:
        raise ValueError("Base reporting year cannot follow the current year")
    if len({r.key for r in d.rows}) != len(d.rows):
        raise ValueError("Duplicate disclosure row keys")
    if any(
        value is not None and not math.isfinite(value)
        for row in d.rows
        for value in (row.current, row.prior, row.base)
    ):
        raise ValueError("All source disclosure values must be finite, including unmapped rows")
    by_key = {r.key: r for r in d.rows}
    for period in ("current", "prior", "base"):
        for basis in ("location", "market"):
            keys = ("scope1", "scope2_" + basis, "scope3", "total_" + basis)
            values = [getattr(by_key[k], period) if k in by_key else None for k in keys]
            if all(v is not None and math.isfinite(v) for v in values):
                numbers = [float(v) for v in values if v is not None]
                if not math.isclose(sum(numbers[:3]), numbers[3], rel_tol=1e-12, abs_tol=0.003):
                    raise ValueError(f"Emissions total does not reconcile: {period}/{basis}")


def plan_instance(
    d: Disclosure, entity_identifier: str, entity_scheme: str, taxonomy_id: str = TAXONOMY_ID
) -> InstancePlan:
    """Validate source boundaries and prepare existing exact facts without serialization."""
    _preflight(d, entity_identifier, entity_scheme, taxonomy_id)
    periods = {"current": d.reporting_year, "prior": d.prior_year, "base": d.base_year}
    ordered_contexts: list[ExportContext] = []
    contexts: dict[tuple[int, tuple[tuple[str, str], ...]], str] = {}
    facts: list[tuple[str, str, str, int, str]] = []
    seen: dict[tuple[str, int, tuple[tuple[str, str], ...]], str] = {}
    source_seen: dict[tuple[str, int, tuple[tuple[str, str], ...]], str] = {}
    units: set[str] = set()
    for row in d.rows:
        m = MAPPINGS.get(row.key)
        if m is None:
            continue
        for label, year in periods.items():
            value = getattr(row, label)
            if year is None or value is None:
                continue
            if m.source_unit == "revenue_intensity":
                if d.revenue_currency not in CURRENCIES:
                    raise ValueError(
                        "A supported ISO 4217 revenue currency is required for populated i"
                        "ntensity facts"
                    )
                expected = f"tCO2e per million {d.revenue_currency} net revenue"
            else:
                expected = m.source_unit
            if row.unit != expected:
                raise ValueError(f"Source unit mismatch for {row.key}: expected {expected}")
            text = _number(value, m.scale, m.decimals)
            if m.export_unit == "pure" and value > 100:
                raise ValueError("Percentage source value must be between 0 and 100")
            original = (m.concept, year, m.dimensions)
            if original in source_seen and source_seen[original] != text:
                raise ValueError("Conflicting facts for the same concept and reporting year")
            source_seen[original] = text
            dims = tuple(
                sorted(m.dimensions + (((BASE_AXIS, BASE_MEMBER),) if label == "base" else ()))
            )
            identity = (m.concept, year, dims)
            if identity in seen:
                if seen[identity] != text:
                    raise ValueError("Conflicting duplicate XBRL facts")
                continue
            seen[identity] = text
            context_key = (year, dims)
            if context_key not in contexts:
                cid = label if not dims else f"{label}-{len(contexts) + 1}"
                contexts[context_key] = cid
                ordered_contexts.append(ExportContext(cid, year, dims))
            units.add(m.export_unit)
            facts.append((m.concept, contexts[context_key], m.export_unit, m.decimals, text))
    if not facts:
        raise ValueError("No populated mapped facts to export")
    return InstancePlan(
        tuple(ordered_contexts), tuple(facts), tuple(sorted(units)), d.revenue_currency
    )
