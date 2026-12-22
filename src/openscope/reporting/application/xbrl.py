"""Export, supported-subset validation and evidence workflows through demonstrated ports."""

from __future__ import annotations

import hashlib
from typing import Any

from openscope.reporting.application.ports import EvidenceWriter, InstanceValidator, InstanceWriter
from openscope.reporting.domain.models import Disclosure
from openscope.reporting.domain.xbrl_catalog import (
    MAPPING_VERSION,
    TAXONOMY_ID,
    catalog,
    require_taxonomy,
)
from openscope.reporting.domain.xbrl_coverage import tagging_report
from openscope.reporting.domain.xbrl_facts import plan_instance


class XbrlExports:
    """Coordinate pure facts with supplied XML, validation and evidence adapters."""

    def __init__(
        self, writer: InstanceWriter, validator: InstanceValidator, evidence: EvidenceWriter
    ) -> None:
        """Bind the concrete serialization dependencies at the composition boundary."""
        self._writer = writer
        self._validator = validator
        self._evidence = evidence

    def to_xbrl(
        self,
        d: Disclosure,
        entity_identifier: str,
        entity_scheme: str,
        taxonomy_id: str = TAXONOMY_ID,
    ) -> str:
        """Plan, serialize and fail closed on generated-subset validation errors."""
        plan = plan_instance(d, entity_identifier, entity_scheme, taxonomy_id)
        xml = self._writer(plan, entity_identifier, entity_scheme, taxonomy_id)
        errors = self._validator(xml)
        if errors:
            raise ValueError("Generated instance failed subset validation: " + "; ".join(errors))
        return xml

    def validation_report(
        self, d: Disclosure, identifier: str, scheme: str, taxonomy_id: str = TAXONOMY_ID
    ) -> dict[str, Any]:
        """Report generated-subset validity with existing warnings, coverage and digest."""
        require_taxonomy(taxonomy_id)
        errors = []
        xml = None
        try:
            xml = self.to_xbrl(d, identifier, scheme, taxonomy_id)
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
        self, d: Disclosure, identifier: str, scheme: str, taxonomy_id: str = TAXONOMY_ID
    ) -> bytes:
        """Build the original five-member evidence archive in the original evaluation order."""
        xml = self.to_xbrl(d, identifier, scheme, taxonomy_id)
        payloads = {
            "instance.xbrl": xml,
            "source-disclosure.json": self._evidence.source(d),
            "coverage.json": self._evidence.metadata(tagging_report(d, taxonomy_id)),
            "validation.json": self._evidence.metadata(
                self.validation_report(d, identifier, scheme, taxonomy_id)
            ),
            "taxonomy-manifest.json": self._evidence.metadata(catalog()),
        }
        return self._evidence.archive(payloads)
