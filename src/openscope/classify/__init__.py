"""Classification feature facade; external adapters are loaded only when explicitly requested."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from openscope.infrastructure.ai.anthropic import LLMClassifier as LLMClassifier
    from openscope.infrastructure.files.classification_ledger import read_ledger as read_ledger
    from openscope.interfaces.library.evaluation import evaluate as evaluate
    from openscope.interfaces.library.evaluation import read_labels as read_labels
    from openscope.interfaces.library.memory import SupplierMemory as SupplierMemory
    from openscope.interfaces.library.review import append_audit_log as append_audit_log
    from openscope.interfaces.library.review import apply_review as apply_review
    from openscope.interfaces.library.review import read_review_csv as read_review_csv
    from openscope.interfaces.library.review import to_activities as to_activities
    from openscope.interfaces.library.review import write_review_csv as write_review_csv
    from openscope.interfaces.library.rules import RuleSet as RuleSet

from openscope.classify.application.classify_ledger import PipelineConfig as PipelineConfig
from openscope.classify.application.classify_ledger import classify_ledger as classify_ledger
from openscope.classify.application.classify_ledger import summarise as summarise
from openscope.classify.domain.models import Classification as Classification
from openscope.classify.domain.models import ClassifiedLine as ClassifiedLine
from openscope.classify.domain.models import Decision as Decision
from openscope.classify.domain.models import LedgerLine as LedgerLine
from openscope.classify.domain.models import Status as Status

__all__ = [
    "PipelineConfig",
    "classify_ledger",
    "summarise",
    "Classification",
    "ClassifiedLine",
    "Decision",
    "LedgerLine",
    "Status",
    "evaluate",
    "read_labels",
    "SupplierMemory",
    "append_audit_log",
    "apply_review",
    "read_review_csv",
    "to_activities",
    "write_review_csv",
    "RuleSet",
    "LLMClassifier",
    "read_ledger",
]


def __getattr__(name: str) -> object:
    """Resolve the intentional library conveniences without eager resource/provider imports."""
    if name == "evaluate":
        from openscope.interfaces.library.evaluation import evaluate

        return evaluate
    if name == "read_labels":
        from openscope.interfaces.library.evaluation import read_labels

        return read_labels
    if name == "SupplierMemory":
        from openscope.interfaces.library.memory import SupplierMemory

        return SupplierMemory
    if name == "append_audit_log":
        from openscope.interfaces.library.review import append_audit_log

        return append_audit_log
    if name == "apply_review":
        from openscope.interfaces.library.review import apply_review

        return apply_review
    if name == "read_review_csv":
        from openscope.interfaces.library.review import read_review_csv

        return read_review_csv
    if name == "to_activities":
        from openscope.interfaces.library.review import to_activities

        return to_activities
    if name == "write_review_csv":
        from openscope.interfaces.library.review import write_review_csv

        return write_review_csv
    if name == "RuleSet":
        from openscope.interfaces.library.rules import RuleSet

        return RuleSet
    if name == "LLMClassifier":
        from openscope.infrastructure.ai.anthropic import LLMClassifier

        return LLMClassifier
    if name == "read_ledger":
        from openscope.infrastructure.files.classification_ledger import read_ledger

        return read_ledger
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    """Include lazy feature exports in namespace discovery."""
    return sorted(set(globals()) | set(__all__))
