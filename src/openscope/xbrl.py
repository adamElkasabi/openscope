"""Temporary compatibility aliases for canonical reporting export owners; delete at Step 13."""

from openscope.infrastructure.serialization.xbrl_validation import (
    validate_instance as validate_instance,
)
from openscope.infrastructure.serialization.xbrl_xml import NS as NS
from openscope.infrastructure.serialization.xbrl_xml import _child as _child
from openscope.reporting.composition import export_bundle as export_bundle
from openscope.reporting.composition import to_xbrl as to_xbrl
from openscope.reporting.composition import validation_report as validation_report
from openscope.reporting.domain.xbrl_catalog import MAPPINGS as MAPPINGS
from openscope.reporting.domain.xbrl_coverage import CONCEPTS as CONCEPTS
from openscope.reporting.domain.xbrl_coverage import tagging_report as tagging_report
from openscope.reporting.domain.xbrl_facts import _number as _number
from openscope.reporting.domain.xbrl_facts import _preflight as _preflight
