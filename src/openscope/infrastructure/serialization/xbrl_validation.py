"""Bounded, network-free parsing and validation of the existing generated XBRL subset."""

from __future__ import annotations

import io
import re
from decimal import Decimal
from xml.etree import ElementTree as ET

from openscope.infrastructure.serialization.xbrl_xml import NS
from openscope.reporting.domain.xbrl_catalog import (
    BASE_AXIS,
    BASE_MEMBER,
    CURRENCIES,
    ENTRY_POINT,
    MAPPINGS,
    TAXONOMY,
)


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
