"""Version-controlled partial ESRS inventory export and supported-subset validation.

No network I/O, arbitrary schemas, extension guessing, or filing-compliance assertion.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import re
import zipfile
from decimal import Decimal, localcontext
from typing import Any
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

from openscope.reporting.domain.models import Disclosure, Framework
from openscope.reporting.domain.xbrl_catalog import (
    BASE_AXIS,
    BASE_MEMBER,
    CURRENCIES,
    ENTRY_POINT,
    LIMITATIONS,
    MAPPING_VERSION,
    MAPPINGS,
    TAXONOMY,
    TAXONOMY_ID,
    UNMAPPED,
    catalog,
    require_taxonomy,
)

NS = {
    "xbrli": "http://www.xbrl.org/2003/instance",
    "link": "http://www.xbrl.org/2003/linkbase",
    "xlink": "http://www.w3.org/1999/xlink",
    "esrs": TAXONOMY,
    "utr": "http://www.xbrl.org/2009/utr",
    "xbrldi": "http://xbrl.org/2006/xbrldi",
    "iso4217": "http://www.xbrl.org/2003/iso4217",
}
# Compatibility alias; consumers needing units/dimensions must use the mapping catalog.
CONCEPTS = {key: value.concept for key, value in MAPPINGS.items()}


def tagging_report(d: Disclosure, taxonomy_id: str = TAXONOMY_ID) -> dict[str, Any]:
    require_taxonomy(taxonomy_id)
    mapped, unmapped, missing = [], [], []
    for r in d.rows:
        m = MAPPINGS.get(r.key)
        if m is None:
            unmapped.append(
                {
                    "key": r.key,
                    "reason": UNMAPPED.get(r.key, "No reviewed mapping for this source metric"),
                }
            )
            continue
        present = [
            p
            for p in ("current", "prior", "base")
            if getattr(r, p) is not None
            and getattr(d, "reporting_year" if p == "current" else p + "_year") is not None
        ]
        mapped.append(
            {
                "key": r.key,
                "concept": "esrs:" + m.concept,
                "dimensions": dict(m.dimensions),
                "source_unit": r.unit,
                "export_unit": m.export_unit,
                "scale": m.scale,
                "note": m.note,
                "populated_periods": present,
            }
        )
        if not present:
            missing.append(r.key)
    return {
        "taxonomy": TAXONOMY,
        "taxonomy_id": taxonomy_id,
        "entry_point": ENTRY_POINT,
        "mapping_version": MAPPING_VERSION,
        "mapped": mapped,
        "unmapped": [u["key"] for u in unmapped],
        "unmapped_details": unmapped,
        "missing_data": missing,
        "coverage": {
            "source_rows": len(d.rows),
            "mapped_rows": len(mapped),
            "populated_mapped_rows": len(mapped) - len(missing),
            "unmapped_rows": len(unmapped),
            "denominator": "Application disclosure rows only, not ESRS requirements",
        },
        "filing_compliant": False,
        "limitations": LIMITATIONS,
    }


def _child(
    parent: ET.Element,
    prefix: str,
    tag: str,
    attrs: dict[str, str] | None = None,
    text: str | None = None,
) -> ET.Element:
    e = ET.SubElement(parent, f"{{{NS[prefix]}}}{tag}", attrs or {})
    e.text = text
    return e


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


def to_xbrl(
    d: Disclosure, entity_identifier: str, entity_scheme: str, taxonomy_id: str = TAXONOMY_ID
) -> str:
    _preflight(d, entity_identifier, entity_scheme, taxonomy_id)
    for prefix, uri in NS.items():
        ET.register_namespace(prefix, uri)
    root = ET.Element(
        f"{{{NS['xbrli']}}}xbrl",
        {"xmlns:utr": NS["utr"], "xmlns:esrs": TAXONOMY, "xmlns:iso4217": NS["iso4217"]},
    )
    # esrs is automatically declared when facts are emitted; avoid duplicate xmlns attributes.
    del root.attrib["xmlns:esrs"]
    _child(
        root,
        "link",
        "schemaRef",
        {f"{{{NS['xlink']}}}type": "simple", f"{{{NS['xlink']}}}href": ENTRY_POINT},
    )
    root.append(
        ET.Comment(f"Partial voluntary {taxonomy_id} {MAPPING_VERSION}; NOT filing compliant")
    )
    periods = {"current": d.reporting_year, "prior": d.prior_year, "base": d.base_year}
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
                ctx = _child(root, "xbrli", "context", {"id": cid})
                entity = _child(ctx, "xbrli", "entity")
                _child(
                    entity,
                    "xbrli",
                    "identifier",
                    {"scheme": entity_scheme},
                    entity_identifier.strip(),
                )
                period = _child(ctx, "xbrli", "period")
                _child(period, "xbrli", "startDate", text=f"{year:04d}-01-01")
                _child(period, "xbrli", "endDate", text=f"{year:04d}-12-31")
                if dims:
                    scenario = _child(ctx, "xbrli", "scenario")
                    for axis, member in dims:
                        _child(
                            scenario,
                            "xbrldi",
                            "explicitMember",
                            {"dimension": "esrs:" + axis},
                            "esrs:" + member,
                        )
            units.add(m.export_unit)
            facts.append((m.concept, contexts[context_key], m.export_unit, m.decimals, text))
    if not facts:
        raise ValueError("No populated mapped facts to export")
    for unit_id in sorted(units):
        unit = _child(root, "xbrli", "unit", {"id": unit_id})
        if unit_id == "tCO2e_per_currency":
            divide = _child(unit, "xbrli", "divide")
            _child(_child(divide, "xbrli", "unitNumerator"), "xbrli", "measure", text="utr:tCO2e")
            _child(
                _child(divide, "xbrli", "unitDenominator"),
                "xbrli",
                "measure",
                text="iso4217:" + str(d.revenue_currency),
            )
        else:
            _child(
                unit,
                "xbrli",
                "measure",
                text="xbrli:pure" if unit_id == "pure" else "utr:" + unit_id,
            )
    for concept, cid, uid, decimals, text in facts:
        _child(
            root,
            "esrs",
            concept,
            {"contextRef": cid, "unitRef": uid, "decimals": str(decimals)},
            text,
        )
    xml = ET.tostring(root, encoding="unicode", xml_declaration=True)
    errors = validate_instance(xml)
    if errors:
        raise ValueError("Generated instance failed subset validation: " + "; ".join(errors))
    return xml


def validate_instance(xml: str) -> list[str]:
    """Bounded, network-free validation of our generated subset, NOT a general XBRL processor."""
    if len(xml.encode()) > 2 * 1024 * 1024 or re.search(r"<!\s*(DOCTYPE|ENTITY)", xml, re.I):
        return ["Unsafe or oversized XML"]
    try:
        # iterparse returns (event, (prefix, URI)); inspect every declaration, including rebinding.
        declarations = [item for _, item in ET.iterparse(io.StringIO(xml), events=("start-ns",))]
        if any(prefix not in NS or NS[prefix] != uri for prefix, uri in declarations):
            return ["Unapproved namespace binding"]
        root = ET.fromstring(xml)
    except ET.ParseError:
        return ["Malformed XML"]
    errors = []
    if root.tag != f"{{{NS['xbrli']}}}xbrl":
        errors.append("Invalid XBRL root")
    refs = root.findall("link:schemaRef", NS)
    if len(refs) != 1 or refs[0].get(f"{{{NS['xlink']}}}href") != ENTRY_POINT:
        errors.append("Unapproved taxonomy entry point")
    contexts = {}
    units = {}
    ids = set()
    for e in root:
        eid = e.get("id")
        if eid:
            if eid in ids:
                errors.append("Duplicate XML ID")
            ids.add(eid)
        if e.tag == f"{{{NS['xbrli']}}}context":
            start = e.findtext("xbrli:period/xbrli:startDate", "", NS)
            end = e.findtext("xbrli:period/xbrli:endDate", "", NS)
            if (
                not re.fullmatch(r"[0-9]{4}-01-01", start)
                or end != start[:4] + "-12-31"
                or start[:4] == "0000"
            ):
                errors.append("Invalid calendar duration context")
            ident = e.find("xbrli:entity/xbrli:identifier", NS)
            if ident is None or not (ident.text or "").strip():
                errors.append("Missing entity identifier")
            dims = tuple(
                sorted(
                    (
                        x.get("dimension", "").removeprefix("esrs:"),
                        (x.text or "").removeprefix("esrs:"),
                    )
                    for x in e.findall("xbrli:scenario/xbrldi:explicitMember", NS)
                )
            )
            if len({axis for axis, _ in dims}) != len(dims):
                errors.append("Duplicate dimension")
            contexts[eid] = (start, end, dims)
        if e.tag == f"{{{NS['xbrli']}}}unit":
            direct = e.findtext("xbrli:measure", None, NS)
            num = e.findtext("xbrli:divide/xbrli:unitNumerator/xbrli:measure", None, NS)
            den = e.findtext("xbrli:divide/xbrli:unitDenominator/xbrli:measure", None, NS)
            units[eid] = (direct, num, den)
    seen = {}
    for e in root:
        if e.tag.startswith("{" + TAXONOMY + "}"):
            concept = e.tag.split("}", 1)[1]
            cid = e.get("contextRef")
            uid = e.get("unitRef")
            if cid not in contexts or uid not in units:
                errors.append("Broken context/unit reference")
                continue
            dims = contexts[cid][2]
            source_dims = tuple((a, m) for a, m in dims if (a, m) != (BASE_AXIS, BASE_MEMBER))
            candidates = [
                m for m in MAPPINGS.values() if m.concept == concept and m.dimensions == source_dims
            ]
            if not candidates:
                errors.append("Unapproved concept/dimensions")
                continue
            mapping = candidates[0]
            measure, num, den = units[uid]
            expected = (
                "xbrli:pure" if mapping.export_unit == "pure" else "utr:" + mapping.export_unit
            )
            if mapping.export_unit == "tCO2e_per_currency":
                if (
                    measure is not None
                    or num != "utr:tCO2e"
                    or den not in {"iso4217:" + c for c in CURRENCIES}
                ):
                    errors.append("Invalid intensity unit")
            elif measure != expected or num is not None or den is not None:
                errors.append("Invalid fact unit")
            try:
                value = Decimal(e.text or "")
                if (
                    not value.is_finite()
                    or value < 0
                    or (mapping.export_unit == "pure" and value > 1)
                ):
                    errors.append("Invalid numeric fact")
            except Exception:
                errors.append("Invalid numeric fact")
                continue
            if e.get("decimals") != str(mapping.decimals):
                errors.append("Invalid fact accuracy")
            identity = (concept, contexts[cid], units[uid])
            if identity in seen:
                errors.append("Duplicate fact aspects")
            seen[identity] = value
        elif e.tag not in {
            f"{{{NS[p]}}}{n}"
            for p, n in [("xbrli", "context"), ("xbrli", "unit"), ("link", "schemaRef")]
        } and isinstance(e.tag, str):
            errors.append("Unexpected instance element")
    if not seen:
        errors.append("No validated facts")
    return sorted(set(errors))


def validation_report(
    d: Disclosure, identifier: str, scheme: str, taxonomy_id: str = TAXONOMY_ID
) -> dict[str, Any]:
    require_taxonomy(taxonomy_id)
    errors = []
    xml = None
    try:
        xml = to_xbrl(d, identifier, scheme, taxonomy_id)
    except ValueError as exc:
        errors.append(str(exc))
    return {
        "valid": not errors,
        "scope": "generated-supported-subset",
        "errors": errors,
        "warnings": [c.message for c in d.checks if c.level.value != "blocker"],
        "xml_sha256": hashlib.sha256(xml.encode()).hexdigest() if xml else None,
        "taxonomy_id": taxonomy_id,
        "mapping_version": MAPPING_VERSION,
        "independent_processor": "not_run_in_request",
        "formula_completeness": "not_evaluated",
        "filing_compliant": False,
        "coverage": tagging_report(d, taxonomy_id),
    }


def export_bundle(
    d: Disclosure, identifier: str, scheme: str, taxonomy_id: str = TAXONOMY_ID
) -> bytes:
    xml = to_xbrl(d, identifier, scheme, taxonomy_id)
    payloads = {
        "instance.xbrl": xml,
        "source-disclosure.json": json.dumps(d.as_dict(), indent=2, allow_nan=False),
        "coverage.json": json.dumps(tagging_report(d, taxonomy_id), indent=2),
        "validation.json": json.dumps(
            validation_report(d, identifier, scheme, taxonomy_id), indent=2
        ),
        "taxonomy-manifest.json": json.dumps(catalog(), indent=2),
    }
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in payloads.items():
            archive.writestr(name, text)
    return output.getvalue()
