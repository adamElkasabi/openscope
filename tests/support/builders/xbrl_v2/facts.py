from __future__ import annotations

from xml.etree import ElementTree as ET

from openscope.infrastructure.serialization.xbrl_xml import NS


def facts(xml: str) -> tuple[ET.Element, list[ET.Element]]:
    root = ET.fromstring(xml)
    return root, [e for e in root if e.tag.startswith("{" + NS["esrs"] + "}")]
