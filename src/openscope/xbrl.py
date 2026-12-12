"""Version-pinned, partial E1-6 XBRL instance export (not an ESEF filing package)."""

import math
from typing import Any
from xml.etree import ElementTree as ET

from openscope.disclosure import Disclosure, Framework

TAXONOMY = "https://xbrl.efrag.org/taxonomy/esrs/2023-12-22"
ENTRY_POINT = TAXONOMY + "/esrs_all.xsd"
NS = {
    "xbrli": "http://www.xbrl.org/2003/instance",
    "link": "http://www.xbrl.org/2003/linkbase",
    "xlink": "http://www.w3.org/1999/xlink",
    "esrs": TAXONOMY,
    "utr": "http://www.xbrl.org/2009/utr",
}
# Verified against official common/esrs_cor.xsd. Unmapped rows are explicitly reported.
CONCEPTS = {
    "scope1": "GrossScope1GreenhouseGasEmissions",
    "scope2_location": "GrossLocationBasedScope2GreenhouseGasEmissions",
    "scope2_market": "GrossMarketBasedScope2GreenhouseGasEmissions",
    "scope3": "GrossScope3GreenhouseGasEmissions",
}


def tagging_report(d: Disclosure) -> dict[str, Any]:
    return {
        "taxonomy": TAXONOMY,
        "entry_point": ENTRY_POINT,
        "mapped": [
            {"key": r.key, "concept": "esrs:" + CONCEPTS[r.key]}
            for r in d.rows
            if r.key in CONCEPTS
        ],
        "unmapped": [r.key for r in d.rows if r.key not in CONCEPTS],
        "limitations": [
            "Partial E1-6 numeric tagging only. No invented extension tags.",
            "2024 Set 1 taxonomy, not the revised 2026 draft.",
            "Not an ESEF/iXBRL filing or an assurance opinion.",
        ],
    }


def to_xbrl(d: Disclosure, entity_identifier: str, entity_scheme: str) -> str:
    if not d.ready:
        raise ValueError("Disclosure has blocking issues; resolve them before XBRL export")
    if d.framework != Framework.ESRS:
        raise ValueError("XBRL export requires the ESRS framework")
    if not d.reporting_year or not entity_identifier.strip() or not entity_scheme.strip():
        raise ValueError("Reporting year, entity identifier and identifier scheme are required")
    for prefix, uri in NS.items():
        ET.register_namespace(prefix, uri)

    def child(
        parent: ET.Element,
        prefix: str,
        tag: str,
        attrs: dict[str, str] | None = None,
        text: str | None = None,
    ) -> ET.Element:
        e = ET.SubElement(parent, f"{{{NS[prefix]}}}{tag}", attrs or {})
        e.text = text
        return e

    root = ET.Element(f"{{{NS['xbrli']}}}xbrl", {"xmlns:utr": NS["utr"]})
    child(
        root,
        "link",
        "schemaRef",
        {
            f"{{{NS['xlink']}}}type": "simple",
            f"{{{NS['xlink']}}}href": ENTRY_POINT,
        },
    )
    root.append(ET.Comment("Partial voluntary Set 1 tagging; not an ESEF filing package"))
    periods = {"current": d.reporting_year, "prior": d.prior_year, "base": d.base_year}
    for label, year in periods.items():
        if year is not None and not 1 <= year <= 9999:
            raise ValueError("Reporting years must be valid calendar years")
        if year is None:
            continue
        ctx = child(root, "xbrli", "context", {"id": label})
        entity = child(ctx, "xbrli", "entity")
        child(entity, "xbrli", "identifier", {"scheme": entity_scheme}, entity_identifier)
        period = child(ctx, "xbrli", "period")
        child(period, "xbrli", "startDate", text=f"{year}-01-01")
        child(period, "xbrli", "endDate", text=f"{year}-12-31")
    unit = child(root, "xbrli", "unit", {"id": "tCO2e"})
    child(unit, "xbrli", "measure", text="utr:tCO2e")
    seen: dict[tuple[str, int], float] = {}
    for row in d.rows:
        concept = CONCEPTS.get(row.key)
        if concept is None:
            continue
        for label, year in periods.items():
            value = getattr(row, label)
            if year is None or value is None:
                continue
            if not math.isfinite(value):
                raise ValueError("XBRL facts must be finite")
            # Base and prior may refer to the same period: do not emit duplicate facts.
            if (concept, year) in seen:
                if f"{seen[concept, year]:.3f}" != f"{value:.3f}":
                    raise ValueError("Conflicting facts for the same concept and reporting year")
                continue
            seen[concept, year] = value
            child(
                root,
                "esrs",
                concept,
                {"contextRef": label, "unitRef": "tCO2e", "decimals": "3"},
                f"{value:.3f}",
            )
    return ET.tostring(root, encoding="unicode", xml_declaration=True)
