"""Serialize reviewed XBRL plans into the original namespace/context/unit/fact layout."""

from __future__ import annotations

from xml.etree import ElementTree as ET

from openscope.reporting.domain.xbrl_catalog import (
    ENTRY_POINT,
    MAPPING_VERSION,
    TAXONOMY,
    TAXONOMY_ID,
)
from openscope.reporting.domain.xbrl_facts import InstancePlan

NS = {
    "xbrli": "http://www.xbrl.org/2003/instance",
    "link": "http://www.xbrl.org/2003/linkbase",
    "xlink": "http://www.w3.org/1999/xlink",
    "esrs": TAXONOMY,
    "utr": "http://www.xbrl.org/2009/utr",
    "xbrldi": "http://xbrl.org/2006/xbrldi",
    "iso4217": "http://www.xbrl.org/2003/iso4217",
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


def write_instance(
    plan: InstancePlan, entity_identifier: str, entity_scheme: str, taxonomy_id: str = TAXONOMY_ID
) -> str:
    """Render the ordered plan; source preflight and subset validation belong to the caller."""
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
    for context in plan.contexts:
        ctx = _child(root, "xbrli", "context", {"id": context.context_id})
        entity = _child(ctx, "xbrli", "entity")
        _child(
            entity,
            "xbrli",
            "identifier",
            {"scheme": entity_scheme},
            entity_identifier.strip(),
        )
        period = _child(ctx, "xbrli", "period")
        _child(period, "xbrli", "startDate", text=f"{context.year:04d}-01-01")
        _child(period, "xbrli", "endDate", text=f"{context.year:04d}-12-31")
        if context.dimensions:
            scenario = _child(ctx, "xbrli", "scenario")
            for axis, member in context.dimensions:
                _child(
                    scenario,
                    "xbrldi",
                    "explicitMember",
                    {"dimension": "esrs:" + axis},
                    "esrs:" + member,
                )
    for unit_id in plan.units:
        unit = _child(root, "xbrli", "unit", {"id": unit_id})
        if unit_id == "tCO2e_per_currency":
            divide = _child(unit, "xbrli", "divide")
            _child(_child(divide, "xbrli", "unitNumerator"), "xbrli", "measure", text="utr:tCO2e")
            _child(
                _child(divide, "xbrli", "unitDenominator"),
                "xbrli",
                "measure",
                text="iso4217:" + str(plan.revenue_currency),
            )
        else:
            _child(
                unit,
                "xbrli",
                "measure",
                text="xbrli:pure" if unit_id == "pure" else "utr:" + unit_id,
            )
    for concept, context_id, unit_id, decimals, text in plan.facts:
        _child(
            root,
            "esrs",
            concept,
            {"contextRef": context_id, "unitRef": unit_id, "decimals": str(decimals)},
            text,
        )
    xml = ET.tostring(root, encoding="unicode", xml_declaration=True)
    return xml
