"""Classify/review/export orchestration with explicit persistence and external operations."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

from openscope.classify.domain import models as cl
from openscope.classify.domain.memory import SupplierMemory
from openscope.classify.domain.review import apply_review, to_activities
from openscope.shared.errors import OpenScopeError
from openscope.workspace.application.callbacks import LLM, InventoryCreator
from openscope.workspace.application.errors import NotFound
from openscope.workspace.application.ports import (
    ClassificationStore,
    Export,
    Review,
    RunLine,
    RunRow,
)


def create(
    store: ClassificationStore,
    content: bytes,
    *,
    name: str,
    threshold: float,
    use_llm: bool,
    currency: str | None,
    internal: bool = False,
    check_name: Callable[[str], None],
    read: Callable[[bytes, str | None], list[cl.LedgerLine]],
    llm_factory: Callable[[], LLM],
    classify: Callable[
        [list[cl.LedgerLine], SupplierMemory, LLM | None, float], list[cl.ClassifiedLine]
    ],
    prune: Callable[[], None],
) -> RunRow:
    """Run the existing create sequence with explicit consumed dependencies."""
    if not internal:
        check_name(name)
    lines = read(content, currency)
    llm = None
    if use_llm:
        llm = llm_factory()
    classified = classify(lines, store.memory(), llm, threshold)
    usage: dict[str, Any] = {}
    if llm is not None:
        u = llm.usage
        usage = {
            "model": llm.model,
            "requests": u.requests,
            "input_tokens": u.input_tokens,
            "cache_read_input_tokens": u.cache_read_input_tokens,
            "output_tokens": u.output_tokens,
            "failed_batches": u.failed_batches,
        }
    run = store.stage(
        name=name,
        threshold=threshold,
        used_llm=llm is not None,
        llm_usage=usage,
        classified=classified,
    )
    store.commit()
    prune()
    return run


def review(
    store: ClassificationStore,
    run: RunRow,
    line_id: str,
    review: Review,
    *,
    known_factor_ids: Callable[[], set[str]],
    now: Callable[[], datetime],
) -> RunLine:
    """Run the existing review sequence with explicit consumed dependencies."""
    row = store.line(run.id, line_id)
    if row is None:
        raise NotFound(f"Line {line_id} not found in run {run.id}")
    current = cl.ClassifiedLine.model_validate(row.data)
    decision = {
        "review_action": review.action,
        "review_category": str(review.scope3_category or ""),
        "review_factor_id": review.factor_id or "",
        "review_note": review.note,
    }
    memory = store.memory()
    outcome = apply_review(
        [(current, decision)],
        review.reviewer,
        known_factor_ids=known_factor_ids(),
        memory=memory,
        now=now(),
    )
    (updated,) = outcome.lines
    row.status = updated.status.value
    row.data = updated.model_dump(mode="json")
    store.append_audit(run, outcome.audit_entries)
    store.save_memory(memory)
    store.commit()
    return row


def export(
    run: RunRow, body: Export, *, create_inventory: InventoryCreator, prune: Callable[[], None]
) -> dict[str, int]:
    """Run the existing export sequence with explicit consumed dependencies."""
    classified = [cl.ClassifiedLine.model_validate(r.data) for r in run.lines]
    activities = to_activities(classified)
    if not activities:
        raise OpenScopeError("No accepted, classified lines to export yet")
    inv = create_inventory(
        name=body.name,
        source="classification",
        activities=activities,
        gwp_set=body.gwp_set,
        reporting_year=body.reporting_year,
    )
    prune()
    pending = sum(1 for c in classified if c.status == cl.Status.NEEDS_REVIEW)
    return dict(inventory_id=inv.id, activities=len(activities), pending_lines=pending)


def lookup(store: ClassificationStore, run_id: int) -> RunRow:
    """Run the existing lookup sequence with explicit consumed dependencies."""
    row = store.get(run_id)
    if row is None:
        raise NotFound(f"Classification run {run_id} not found")
    return row
