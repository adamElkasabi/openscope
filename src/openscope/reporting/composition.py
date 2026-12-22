"""Wire the existing in-memory export adapters; no report or validation policy here."""

from openscope.infrastructure.serialization.xbrl_bundle import JsonZipEvidence
from openscope.infrastructure.serialization.xbrl_validation import (
    validate_instance as validate_instance,
)
from openscope.infrastructure.serialization.xbrl_xml import write_instance
from openscope.reporting.application.xbrl import XbrlExports
from openscope.reporting.domain.xbrl_coverage import tagging_report as tagging_report

_exports = XbrlExports(write_instance, validate_instance, JsonZipEvidence())
to_xbrl = _exports.to_xbrl
validation_report = _exports.validation_report
export_bundle = _exports.export_bundle
