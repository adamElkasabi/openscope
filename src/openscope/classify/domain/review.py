"""Deterministic human review and spend-activity conversion, without I/O or clock reads."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime

from openscope.accounting.domain.models import ActivityRecord
from openscope.classify.domain.memory import MemoryEntry, SupplierMemory
from openscope.classify.domain.models import (
    Classification,
    ClassifiedLine,
    Decision,
    Source,
    Status,
)
from openscope.shared.errors import OpenScopeError
from openscope.shared.reporting import CalculationMethod, Scope, Scope3Category

__all__ = ["REVIEW_COLUMNS", "ReviewOutcome", "apply_review", "to_activities"]

# Historical review interchange contract; only the file adapter handles CSV.
REVIEW_COLUMNS = [
    "line_id",
    "date",
    "supplier",
    "description",
    "account",
    "account_name",
    "amount",
    "currency",
    "status",
    "decision",
    "scope3_category",
    "factor_id",
    "confidence",
    "source",
    "rationale",
    "review_action",
    "review_category",
    "review_factor_id",
    "review_note",
]


@dataclass
class ReviewOutcome:
    """Mutable reviewed lines, proposed audit records and pending identifiers."""

    lines: list[ClassifiedLine]
    audit_entries: list[dict[str, object]] = field(default_factory=list)
    still_pending: list[str] = field(default_factory=list)


def apply_review(
    rows: Sequence[tuple[ClassifiedLine, dict[str, str]]],
    reviewer: str,
    *,
    known_factor_ids: set[str] | None = None,
    memory: SupplierMemory | None = None,
    now: datetime,
) -> ReviewOutcome:
    """Apply explicit review edits using a supplied timestamp.

    Args:
        rows: Ordered proposals paired with reviewer-edit dictionaries.
        reviewer: Nonblank name recorded verbatim in audit attribution.
        known_factor_ids: Optional allowed factor IDs for override decisions.
        memory: Optional explicit mutable memory updated as decisions are processed.
        now: Caller-supplied audit timestamp; the domain never reads a clock.

    Returns:
        Reviewed lines, audit records and pending identifiers. Does not write files.

    Raises:
        OpenScopeError: Reviewer, action, acceptance or override requirements fail.
        ValueError: A supplied override category cannot be interpreted.

    Earlier memory updates are retained if a later row fails, as historically.
    This direct policy is not an atomic transaction or an immutable snapshot.
    """
    if not reviewer.strip():
        raise OpenScopeError("A reviewer name is required for the audit trail")
    ts = now.isoformat(timespec="seconds")
    outcome = ReviewOutcome(lines=[])

    for n, (c, review) in enumerate(rows, start=2):
        action = review.get("review_action", "").lower()
        before = c.classification
        if not action:
            outcome.lines.append(c)
            if c.status == Status.NEEDS_REVIEW:
                outcome.still_pending.append(c.line.line_id)
            continue

        if action == "accept":
            if before.decision == Decision.UNSURE or (
                before.decision == Decision.CLASSIFY and not before.factor_id
            ):
                raise OpenScopeError(
                    f"row {n} ({c.line.line_id}): cannot 'accept' an incomplete proposal; "
                    "use 'override' with review_category and review_factor_id"
                )
            after = before.model_copy(update={"source": Source.REVIEWER, "confidence": 1.0})
        elif action == "exclude":
            after = Classification(
                decision=Decision.EXCLUDE,
                confidence=1.0,
                source=Source.REVIEWER,
                rationale=review.get("review_note") or "excluded by reviewer",
            )
        elif action == "override":
            cat, fid = review.get("review_category", ""), review.get("review_factor_id", "")
            if not cat or not fid:
                raise OpenScopeError(
                    f"row {n} ({c.line.line_id}): override needs review_category and "
                    "review_factor_id"
                )
            if known_factor_ids is not None and fid not in known_factor_ids:
                raise OpenScopeError(f"row {n} ({c.line.line_id}): unknown factor_id '{fid}'")
            after = Classification(
                decision=Decision.CLASSIFY,
                scope3_category=Scope3Category(int(cat)),
                factor_id=fid,
                confidence=1.0,
                source=Source.REVIEWER,
                rationale=review.get("review_note") or "set by reviewer",
            )
        else:
            raise OpenScopeError(f"row {n} ({c.line.line_id}): unknown review_action '{action}'")

        outcome.lines.append(
            ClassifiedLine(
                line=c.line,
                classification=after,
                status=Status.EXCLUDED if after.decision == Decision.EXCLUDE else Status.REVIEWED,
            )
        )
        outcome.audit_entries.append(
            {
                "timestamp": ts,
                "reviewer": reviewer,
                "line_id": c.line.line_id,
                "action": action,
                "before": before.model_dump(mode="json"),
                "after": after.model_dump(mode="json"),
                "note": review.get("review_note", ""),
            }
        )
        if memory is not None and c.line.supplier:
            memory.remember(
                c.line.supplier,
                MemoryEntry(
                    decision=after.decision,
                    scope3_category=after.scope3_category,
                    factor_id=after.factor_id,
                    reviewer=reviewer,
                    reviewed_at=ts,
                ),
            )
    return outcome


def to_activities(lines: Sequence[ClassifiedLine]) -> list[ActivityRecord]:
    """Accepted, classified lines → spend-based activities (excluded/pending lines skipped)."""
    acts = []
    for c in lines:
        cl = c.classification
        if c.status not in (Status.AUTO_ACCEPTED, Status.REVIEWED):
            continue
        if cl.decision != Decision.CLASSIFY or not cl.factor_id or not cl.scope3_category:
            continue
        acts.append(
            ActivityRecord(
                activity_id=c.line.line_id,
                description=f"{c.line.supplier} - {c.line.description}".strip(" -"),
                quantity=abs(c.line.amount),
                unit=c.line.currency,
                scope=Scope.SCOPE_3,
                scope3_category=cl.scope3_category,
                factor_id=cl.factor_id,
                method=CalculationMethod.SPEND_BASED,
                price_year=c.line.date.year if c.line.date else None,
                supplier=c.line.supplier or None,
            )
        )
    return acts
