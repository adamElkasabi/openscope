"""Original orchestration, pending batches and 900 acceptance outcomes."""

import json
import pickle
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from openscope import classify as public
from openscope.classify.application import classify_ledger as legacy__classify_ledger
from openscope.classify.application.classify_ledger import (
    UNCLASSIFIED,
    PipelineConfig,
    classify_ledger,
    status_for,
    summarise,
)
from openscope.classify.application.ports import Classifier
from openscope.classify.domain.memory import MemoryEntry, SupplierMemory
from openscope.classify.domain.models import Classification, Decision, LedgerLine
from openscope.classify.domain.rules import Rule, RuleSet
from tests.support.contracts.compatibility import historical_pickle_boundary

_BASELINE: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures/pipeline-before.json").read_text()
)


class _Classifier:
    def __init__(self, response: dict[str, Classification], error: bool) -> None:
        self.response = response
        self.error = error
        self.calls: list[list[str]] = []

    def classify(self, lines: Sequence[LedgerLine]) -> dict[str, Classification]:
        self.calls.append([line.line_id for line in lines])
        if self.error:
            raise RuntimeError("captured provider failure")
        return self.response


@pytest.mark.parametrize("case", _BASELINE["cases"], ids=lambda case: str(case["name"]))
def test_original_pipeline_outcomes_calls_and_references(case: dict[str, Any]) -> None:
    lines = [LedgerLine.model_validate(row) for row in case["lines"]]
    rules = RuleSet([Rule("tax", "description", re.compile("tax", re.I), Decision.EXCLUDE)])
    memory = SupplierMemory(
        {
            "acme": MemoryEntry(
                decision="classify",
                scope3_category=1,
                factor_id="F",
                reviewer="R",
                reviewed_at="2025-01-02",
            )
        }
    )
    fake = _Classifier(
        {
            key: Classification.model_validate(value)
            for key, value in (case["response"] or {}).items()
        },
        case["error"],
    )
    classifier: Classifier | None = fake if case["response"] is not None else None
    actual: dict[str, Any]
    try:
        output = classify_ledger(
            lines,
            rules if case["rules"] else None,
            memory if case["memory"] else None,
            classifier,
            PipelineConfig(**(case["config"] or {})),
        )
    except RuntimeError as error:
        actual = {"error": type(error).__name__, "message": str(error)}
    else:
        actual = {
            "lines": [row.model_dump(mode="json") for row in output],
            "summary": summarise(output),
            "input_identity": [row.line is lines[index] for index, row in enumerate(output)],
            "fallback_identity": [row.classification is UNCLASSIFIED for row in output],
        }
    assert actual == case["expected"]
    assert fake.calls == case["calls"]


def test_all_original_status_combinations() -> None:
    for case in _BASELINE["status_matrix"]:
        assert (
            status_for(
                Classification.model_validate(case["classification"]),
                PipelineConfig(**case["config"]),
            ).value
            == case["status"]
        )


def test_public_legacy_policy_identity_and_real_original_config_pickle() -> None:
    for name in legacy__classify_ledger.__all__:
        assert getattr(legacy__classify_ledger, name) is globals()[name]
    for name in ["PipelineConfig", "classify_ledger", "summarise"]:
        assert getattr(public, name) is globals()[name]
    config = historical_pickle_boundary(_BASELINE["legacy_config_pickle"])
    if config is None:
        return
    assert type(config) is PipelineConfig
    assert config == PipelineConfig(0.95, False)
    assert pickle.loads(pickle.dumps(config)) == config
