"""Only external operations genuinely consumed by workspace workflows."""

from collections.abc import Sequence
from typing import Protocol

from openscope.accounting.domain.models import ActivityRecord
from openscope.classify.application.ports import Classifier
from openscope.workspace.application.ports import InventoryRow, RunRow


class InventoryCreator(Protocol):
    """Create and commit an inventory at the existing use-case boundary."""

    def __call__(
        self,
        *,
        name: str,
        source: str,
        activities: Sequence[ActivityRecord],
        gwp_set: str,
        reporting_year: int | None,
        derive_cat3: bool = False,
        actor: str = "",
    ) -> InventoryRow:
        """Create the inventory from explicit accounting options."""
        ...


class RunCreator(Protocol):
    """Create a classified run at its existing boundary."""

    def __call__(
        self,
        content: bytes,
        *,
        name: str,
        threshold: float,
        use_llm: bool,
        currency: str | None,
        internal: bool = False,
    ) -> RunRow:
        """Create the run without combining commits with inventory creation."""
        ...


class Usage(Protocol):
    """Read the original provider's reported counters, not provider internals."""

    requests: int
    input_tokens: int
    cache_read_input_tokens: int
    output_tokens: int
    failed_batches: list[str]


class LLM(Classifier, Protocol):
    """Use classification plus the existing observed provider metadata."""

    @property
    def model(self) -> str:
        """Read the existing configured provider model label."""
        ...

    @property
    def usage(self) -> Usage:
        """Read the existing usage counters after classification."""
        ...
