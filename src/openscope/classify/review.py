"""Compatibility review API: optional clock default and lazy file conveniences.

Review policy produces audit records; append_audit_log writes them separately.
Neither a mutable ReviewOutcome nor an append-only file is tamper-proof evidence.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from openscope.classify.domain.memory import SupplierMemory
from openscope.classify.domain.models import ClassifiedLine
from openscope.classify.domain.review import REVIEW_COLUMNS as REVIEW_COLUMNS
from openscope.classify.domain.review import ReviewOutcome as ReviewOutcome
from openscope.classify.domain.review import apply_review as _apply_review
from openscope.classify.domain.review import to_activities as to_activities

__all__ = [
    "REVIEW_COLUMNS",
    "ReviewOutcome",
    "apply_review",
    "to_activities",
    "write_review_csv",
    "read_review_csv",
    "append_audit_log",
]


def apply_review(
    rows: Sequence[tuple[ClassifiedLine, dict[str, str]]],
    reviewer: str,
    *,
    known_factor_ids: set[str] | None = None,
    memory: SupplierMemory | None = None,
    now: datetime | None = None,
) -> ReviewOutcome:
    """Retain the optional current-UTC default outside the deterministic policy."""
    return _apply_review(
        rows,
        reviewer,
        known_factor_ids=known_factor_ids,
        memory=memory,
        now=now or datetime.now(UTC),
    )


def write_review_csv(classified: Sequence[ClassifiedLine], path: str | Path) -> None:
    """Write proposals using the explicit review file adapter."""
    from openscope.infrastructure.files.classification_review import write_review_csv as write

    write(classified, path)


def read_review_csv(path: str | Path) -> list[tuple[ClassifiedLine, dict[str, str]]]:
    """Read reviewer edits using the explicit review file adapter."""
    from openscope.infrastructure.files.classification_review import read_review_csv as read

    return read(path)


def append_audit_log(entries: Sequence[dict[str, object]], path: str | Path) -> None:
    """Append audit records using the explicit review file adapter."""
    from openscope.infrastructure.files.classification_review import append_audit_log as append

    append(entries, path)
