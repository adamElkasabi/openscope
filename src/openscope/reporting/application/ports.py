"""Consumer-owned serialization/validation contracts used by export workflows."""

from collections.abc import Mapping
from typing import Protocol

from openscope.reporting.domain.models import Disclosure
from openscope.reporting.domain.xbrl_facts import InstancePlan


class InstanceWriter(Protocol):
    """Render a pure reviewed plan without owning source policy or validation."""

    def __call__(
        self, plan: InstancePlan, entity_identifier: str, entity_scheme: str, taxonomy_id: str
    ) -> str:
        """Return the serialized instance text."""
        ...


class InstanceValidator(Protocol):
    """Validate serialized XML without network access or application orchestration."""

    def __call__(self, xml: str) -> list[str]:
        """Return the existing supported-subset diagnostics."""
        ...


class EvidenceWriter(Protocol):
    """Preserve source/metadata encoding and ordered in-memory evidence archiving."""

    def source(self, report: Disclosure) -> str:
        """Encode source disclosure using the strict original JSON policy."""
        ...

    def metadata(self, value: Mapping[str, object]) -> str:
        """Encode a coverage, validation or catalog projection."""
        ...

    def archive(self, payloads: Mapping[str, str]) -> bytes:
        """Archive already ordered payload strings."""
        ...
