"""Original review decisions/errors, exact files and memory/evaluation compatibility."""

import dataclasses
import inspect
import json
import pickle
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from openscope.classify.domain.evaluation import EvalReport, evaluate
from openscope.classify.domain.memory import MemoryEntry, SupplierMemory, normalise_supplier
from openscope.classify.domain.models import ClassifiedLine, LedgerLine
from openscope.classify.domain.review import ReviewOutcome, apply_review, to_activities
from openscope.infrastructure.files.classification_evaluation import read_labels
from openscope.infrastructure.files.classification_memory import (
    load_supplier_memory,
    save_supplier_memory,
)
from openscope.infrastructure.files.classification_review import (
    append_audit_log,
    read_review_csv,
    write_review_csv,
)
from openscope.interfaces.library import evaluation as public_evaluate__evaluation
from openscope.interfaces.library import memory as legacy_memory__memory
from openscope.interfaces.library import review as legacy_review__review
from openscope.shared.errors import OpenScopeError
from tests.support.contracts.compatibility import historical_pickle_boundary

_BASELINE: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures/review-before.json").read_text()
)
_NOW = datetime.fromisoformat(_BASELINE["now"])


def _json(value: object) -> Any:
    return json.loads(json.dumps(value))


def _memory(memory: SupplierMemory) -> dict[str, Any]:
    return {key: entry.model_dump(mode="json") for key, entry in memory.entries.items()}


@pytest.mark.parametrize("legacy", [False, True])
@pytest.mark.parametrize("case", _BASELINE["review_cases"], ids=lambda case: str(case["name"]))
def test_complete_original_review_outcomes_errors_and_memory_effects(
    case: dict[str, Any],
    legacy: bool,
) -> None:
    rows = [(ClassifiedLine.model_validate(row["line"]), row["review"]) for row in case["rows"]]
    memory = legacy_memory__memory.SupplierMemory() if legacy else SupplierMemory()
    function = legacy_review__review.apply_review if legacy else apply_review
    actual: dict[str, Any]
    try:
        outcome = function(
            rows, case["reviewer"], known_factor_ids={"F", "G"}, memory=memory, now=_NOW
        )
    except (ValueError, OpenScopeError) as error:
        actual = {"error": type(error).__name__, "message": str(error), "memory": _memory(memory)}
    else:
        actual = {
            "lines": [line.model_dump(mode="json") for line in outcome.lines],
            "audit": outcome.audit_entries,
            "pending": outcome.still_pending,
            "activities": [
                activity.model_dump(mode="json") for activity in to_activities(outcome.lines)
            ],
            "memory": _memory(memory),
        }
    assert _json(actual) == case["expected"]


def test_original_supplier_normalization_lookup_and_memory_schema() -> None:
    memory = SupplierMemory(
        {
            key: MemoryEntry.model_validate(value)
            for key, value in _BASELINE["memory_entries"].items()
        }
    )
    for name, key in _BASELINE["normalised"].items():
        assert normalise_supplier(name) == key
        hit = memory.lookup(LedgerLine(line_id="L", amount=1, currency="USD", supplier=name))
        assert (hit.model_dump(mode="json") if hit else None) == _BASELINE["lookups"][name]
    schema = MemoryEntry.model_json_schema()
    assert schema.pop("description") == MemoryEntry.__doc__
    assert schema == _BASELINE["memory_schema"]


@pytest.mark.parametrize("case", _BASELINE["evaluation_cases"], ids=lambda case: str(case["name"]))
def test_original_evaluation_fields_errors_and_formatted_report(case: dict[str, Any]) -> None:
    lines = [ClassifiedLine.model_validate(row) for row in case["lines"]]
    actual: dict[str, Any]
    try:
        report = evaluate(lines, case["labels"])
    except ValueError as error:
        actual = {"error": type(error).__name__, "message": str(error)}
    else:
        actual = {"fields": dataclasses.asdict(report), "dict": report.as_dict()}
    assert _json(actual) == case["expected"]


@pytest.mark.parametrize("legacy", [False, True])
def test_exact_original_review_memory_audit_and_label_file_bytes(
    tmp_path: Path,
    legacy: bool,
) -> None:
    rows = [ClassifiedLine.model_validate(row) for row in _BASELINE["review_file_lines"]]
    writer = legacy_review__review.write_review_csv if legacy else write_review_csv
    reader = legacy_review__review.read_review_csv if legacy else read_review_csv
    append = legacy_review__review.append_audit_log if legacy else append_audit_log
    review_path = tmp_path / "review.csv"
    writer(rows, review_path)
    assert review_path.read_bytes() == _BASELINE["review_csv"].encode()
    assert [
        {"line": line.model_dump(mode="json"), "review": edit} for line, edit in reader(review_path)
    ] == _BASELINE["review_parsed"]
    entries = {
        key: MemoryEntry.model_validate(value) for key, value in _BASELINE["memory_entries"].items()
    }
    memory = legacy_memory__memory.SupplierMemory(entries) if legacy else SupplierMemory(entries)
    path = tmp_path / "memory.json"
    loaded: SupplierMemory
    if legacy:
        assert isinstance(memory, legacy_memory__memory.SupplierMemory)
        memory.save(path)
        loaded = legacy_memory__memory.SupplierMemory.load(path)
    else:
        save_supplier_memory(memory, path)
        loaded = load_supplier_memory(path)
    assert path.read_bytes() == _BASELINE["memory_json"].encode()
    assert _memory(loaded) == _BASELINE["memory_loaded"]
    loader = legacy_memory__memory.SupplierMemory.load if legacy else load_supplier_memory
    assert len(loader(tmp_path / "absent.json")) == _BASELINE["missing_memory"]
    outcome = apply_review([(rows[0], {"review_action": "accept"})], "Reviewer", now=_NOW)
    path = tmp_path / "audit.jsonl"
    append(outcome.audit_entries, path)
    append(outcome.audit_entries, path)
    assert path.read_bytes() == _BASELINE["audit_bytes"].encode()
    path = tmp_path / "labels.csv"
    path.write_text(_BASELINE["label_csv"])
    assert read_labels(path) == _BASELINE["labels"]


def test_original_pickles_aliases_and_optional_timestamp_boundary() -> None:
    assert legacy_memory__memory.MemoryEntry is MemoryEntry
    assert legacy_memory__memory.normalise_supplier is normalise_supplier
    assert legacy_memory__memory.SupplierMemory.lookup is SupplierMemory.lookup
    assert legacy_review__review.ReviewOutcome is ReviewOutcome
    assert legacy_review__review.to_activities is to_activities
    assert public_evaluate__evaluation.evaluate is evaluate
    assert inspect.signature(apply_review).parameters["now"].default is inspect.Parameter.empty
    assert inspect.signature(legacy_review__review.apply_review).parameters["now"].default is None
    types = {
        "MemoryEntry": MemoryEntry,
        "SupplierMemory": legacy_memory__memory.SupplierMemory,
        "ReviewOutcome": ReviewOutcome,
        "EvalReport": EvalReport,
    }
    for name, payload in _BASELINE["legacy_pickles"].items():
        value = historical_pickle_boundary(payload)
        if value is None:
            continue
        assert type(value) is types[name]
        assert type(pickle.loads(pickle.dumps(value))) is type(value)


def test_legacy_optional_clock_default_is_supplied_only_by_compatibility_boundary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Clock:
        @staticmethod
        def now(zone: object) -> datetime:
            return _NOW

    monkeypatch.setattr(legacy_review__review, "datetime", Clock)
    proposal = ClassifiedLine.model_validate(_BASELINE["review_file_lines"][0])
    outcome = legacy_review__review.apply_review(
        [(proposal, {"review_action": "accept"})], "Reviewer"
    )
    assert outcome.audit_entries[0]["timestamp"] == _NOW.isoformat(timespec="seconds")
