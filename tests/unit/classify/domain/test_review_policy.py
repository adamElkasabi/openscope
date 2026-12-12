"""Hand-calculated review/memory/evaluation expectations, not golden snapshots."""

import builtins
from datetime import UTC, datetime
from importlib import resources
from typing import NoReturn

import pytest

from openscope.classify.domain.evaluation import evaluate
from openscope.classify.domain.memory import MemoryEntry, SupplierMemory
from openscope.classify.domain.models import ClassifiedLine
from openscope.classify.domain.review import apply_review, to_activities
from openscope.shared.errors import OpenScopeError

_NOW = datetime(2025, 1, 2, 3, 4, 5, tzinfo=UTC)


def _line(identifier: str, **updates: object) -> ClassifiedLine:
    data: dict[str, object] = {
        "line": {
            "line_id": identifier,
            "amount": -125.25,
            "currency": "EUR",
            "supplier": "Acme Ltd.",
            "description": "consulting",
            "date": "2024-12-15",
        },
        "classification": {
            "decision": "classify",
            "scope3_category": 1,
            "factor_id": "F",
            "confidence": 0.8,
            "source": "llm",
        },
        "status": "needs_review",
    }
    return ClassifiedLine.model_validate(data | updates)


def test_explicit_timestamp_review_produces_audit_memory_and_activity_without_io() -> None:
    proposal = _line("A")
    memory = SupplierMemory()

    def forbidden(*args: object, **kwargs: object) -> NoReturn:
        raise AssertionError("review attempted I/O")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(builtins, "open", forbidden)
        patch.setattr(resources, "files", forbidden)
        outcome = apply_review(
            [(proposal, {"review_action": "accept"})],
            "R",
            memory=memory,
            known_factor_ids={"F"},
            now=_NOW,
        )
        assert outcome.lines[0].status.value == "reviewed"
        assert outcome.lines[0].line is proposal.line
        assert outcome.lines[0].classification.source.value == "reviewer"
        assert proposal.classification.source.value == "llm"
        assert outcome.audit_entries[0]["timestamp"] == "2025-01-02T03:04:05+00:00"
        assert outcome.audit_entries[0]["before"] == proposal.classification.model_dump(mode="json")
        assert memory.entries["acme"].reviewer == "R"
        hit = memory.lookup(proposal.line)
        assert hit is not None and hit.confidence == 0.95
        (activity,) = to_activities(outcome.lines)
        assert activity.quantity == 125.25
        assert activity.unit == "EUR" and activity.price_year == 2024
        assert activity.scope.value == 3 and activity.scope3_category == 1
        assert activity.description == "Acme Ltd. - consulting"
        assert not outcome.still_pending


def test_direct_review_retains_partial_memory_mutation_on_later_error() -> None:
    memory = SupplierMemory()
    with pytest.raises(OpenScopeError, match="unknown review_action"):
        apply_review(
            [(_line("A"), {"review_action": "accept"}), (_line("B"), {"review_action": "invalid"})],
            "R",
            memory=memory,
            now=_NOW,
        )
    # This migration deliberately does not pretend the batch is transactional.
    assert memory.entries["acme"].reviewer == "R"


def test_memory_copies_keys_retains_entry_references_and_returns_fresh_suggestions() -> None:
    entry = MemoryEntry(decision="exclude", reviewer="R", reviewed_at="2025-01-02T03:04:05Z")
    source = {"acme": entry}
    memory = SupplierMemory(source)
    source.clear()
    assert memory.entries["acme"] is entry
    hit = memory.lookup(_line("A").line)
    assert hit is not None
    hit.rationale = "edited"
    assert memory.lookup(_line("A").line) != hit
    memory.remember("Ltd. GmbH", entry)
    assert len(memory) == 1


def test_evaluation_metrics_use_label_overlap_and_original_automatic_status_definition() -> None:
    rows = [
        _line("A", status="auto_accepted"),
        _line(
            "B",
            classification={
                "decision": "classify",
                "scope3_category": 6,
                "factor_id": "G",
                "confidence": 0.8,
                "source": "llm",
            },
        ),
        _line(
            "C",
            status="excluded",
            classification={"decision": "exclude", "confidence": 1, "source": "rule"},
        ),
        _line("D", classification={"decision": "unsure", "confidence": 0, "source": "none"}),
    ]
    result = evaluate(rows, {"A": "cat1", "B": "cat1", "C": "exclude", "D": "cat6"})
    assert result.accuracy == result.coverage == 0.5
    assert result.auto_precision == 1
    assert result.per_category["cat1"] == {"precision": 1, "recall": 0.5, "support": 2}
    assert result.errors == [("B", "cat1", "cat6"), ("D", "cat6", "unsure")]
    assert evaluate([rows[1]], {"B": "cat1"}).auto_precision is None
    with pytest.raises(ValueError, match="No overlap"):
        evaluate(rows, {"unknown": "cat1"})
