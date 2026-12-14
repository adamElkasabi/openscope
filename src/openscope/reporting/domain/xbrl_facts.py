"""Pure preflight, exact numeric conversion and ordered XBRL fact planning.

No XML/ZIP parsing or rendering, file/network I/O, framework or adapter imports.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from decimal import Decimal, localcontext
from typing import NamedTuple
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

Dimensions = tuple[tuple[str, str], ...]
ContextKey = tuple[int, Dimensions]
FactIdentity = tuple[str, int, Dimensions]


class ExportFact(NamedTuple):
    """Named fact fields with the existing five-item tuple behavior and ordering."""

    concept: str
    context_id: str
    unit_id: str
    decimals: int
    text: str


@dataclass(frozen=True)
class ExportContext:
    """An ordered context identity with a calendar year and explicit dimensions."""

    context_id: str
    year: int
    dimensions: Dimensions


@dataclass(frozen=True)
class InstancePlan:
    """Immutable serialization input preserving original context/fact/unit ordering."""

    contexts: tuple[ExportContext, ...]
    facts: tuple[ExportFact, ...]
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
    contexts: dict[ContextKey, str] = {}
    facts: list[ExportFact] = []
    exported_facts: dict[FactIdentity, str] = {}
    source_facts: dict[FactIdentity, str] = {}
    units: set[str] = set()
    for row in d.rows:
        mapping = MAPPINGS.get(row.key)
        if mapping is None:
            continue
        for label, year in periods.items():
            value = getattr(row, label)
            if year is None or value is None:
                continue
            if mapping.source_unit == "revenue_intensity":
                if d.revenue_currency not in CURRENCIES:
                    raise ValueError(
                        "A supported ISO 4217 revenue currency is required for populated "
                        "intensity facts"
                    )
                expected = f"tCO2e per million {d.revenue_currency} net revenue"
            else:
                expected = mapping.source_unit
            if row.unit != expected:
                raise ValueError(f"Source unit mismatch for {row.key}: expected {expected}")
            text = _number(value, mapping.scale, mapping.decimals)
            if mapping.export_unit == "pure" and value > 100:
                raise ValueError("Percentage source value must be between 0 and 100")
            source_identity = (mapping.concept, year, mapping.dimensions)
            if source_identity in source_facts and source_facts[source_identity] != text:
                raise ValueError("Conflicting facts for the same concept and reporting year")
            source_facts[source_identity] = text
            dimensions = tuple(
                sorted(
                    mapping.dimensions + (((BASE_AXIS, BASE_MEMBER),) if label == "base" else ())
                )
            )
            identity = (mapping.concept, year, dimensions)
            if identity in exported_facts:
                if exported_facts[identity] != text:
                    raise ValueError("Conflicting duplicate XBRL facts")
                continue
            exported_facts[identity] = text
            context_key = (year, dimensions)
            if context_key not in contexts:
                context_id = label if not dimensions else f"{label}-{len(contexts) + 1}"
                contexts[context_key] = context_id
                ordered_contexts.append(ExportContext(context_id, year, dimensions))
            units.add(mapping.export_unit)
            facts.append(
                ExportFact(
                    mapping.concept,
                    contexts[context_key],
                    mapping.export_unit,
                    mapping.decimals,
                    text,
                )
            )
    if not facts:
        raise ValueError("No populated mapped facts to export")
    return InstancePlan(
        tuple(ordered_contexts), tuple(facts), tuple(sorted(units)), d.revenue_currency
    )
