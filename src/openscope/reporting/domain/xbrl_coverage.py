"""Supported application-row tagging coverage and explicit unmapped boundaries."""

from __future__ import annotations

from typing import Any

from openscope.reporting.domain.models import Disclosure
from openscope.reporting.domain.xbrl_catalog import (
    ENTRY_POINT,
    LIMITATIONS,
    MAPPING_VERSION,
    MAPPINGS,
    TAXONOMY,
    TAXONOMY_ID,
    UNMAPPED,
    require_taxonomy,
)

CONCEPTS = {key: value.concept for key, value in MAPPINGS.items()}


def tagging_report(d: Disclosure, taxonomy_id: str = TAXONOMY_ID) -> dict[str, Any]:
    """Describe application-row mapping coverage, never filing completeness."""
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
