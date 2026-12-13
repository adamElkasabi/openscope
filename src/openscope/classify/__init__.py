"""AI-assisted classification of ledger spend into GHG Protocol Scope 3 categories."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from openscope.infrastructure.ai.anthropic import LLMClassifier as LLMClassifier
    from openscope.infrastructure.files.classification_ledger import read_ledger as read_ledger

from openscope.classify.application.classify_ledger import (
    PipelineConfig,
    classify_ledger,
    summarise,
)
from openscope.classify.domain.models import (
    Classification,
    ClassifiedLine,
    Decision,
    LedgerLine,
    Status,
)
from openscope.classify.evaluate import evaluate, read_labels
from openscope.classify.memory import SupplierMemory
from openscope.classify.review import (
    append_audit_log,
    apply_review,
    read_review_csv,
    to_activities,
    write_review_csv,
)
from openscope.classify.rules import RuleSet

__all__ = [
    "Classification",
    "ClassifiedLine",
    "Decision",
    "LLMClassifier",
    "LedgerLine",
    "PipelineConfig",
    "RuleSet",
    "Status",
    "SupplierMemory",
    "append_audit_log",
    "apply_review",
    "classify_ledger",
    "evaluate",
    "read_labels",
    "read_ledger",
    "read_review_csv",
    "summarise",
    "to_activities",
    "write_review_csv",
]


def __getattr__(name: str) -> object:
    """Resolve the two concrete adapter exports lazily, preserving public import names."""
    if name == "LLMClassifier":
        from openscope.infrastructure.ai.anthropic import LLMClassifier

        return LLMClassifier
    if name == "read_ledger":
        from openscope.infrastructure.files.classification_ledger import read_ledger

        return read_ledger
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    """Include lazy adapter exports in ordinary public namespace discovery."""
    return sorted(set(globals()) | set(__all__))
