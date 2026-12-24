"""Original provider payloads/results/errors/usage and ledger CSV adapter behavior."""

import dataclasses
import json
import pickle
from pathlib import Path
from types import SimpleNamespace as NS
from typing import Any

import pytest

from openscope import classify as public
from openscope.classify.application.ports import Classifier
from openscope.classify.domain.models import LedgerLine
from openscope.factors.domain.models import EmissionFactor
from openscope.infrastructure.ai import anthropic as legacy_llm__anthropic
from openscope.infrastructure.ai.anthropic import LLMClassifier, Usage
from openscope.infrastructure.files import (
    classification_ledger as legacy_ledger__classification_ledger,
)
from openscope.infrastructure.files.classification_ledger import read_ledger
from openscope.shared.errors import OpenScopeError
from tests.support.contracts.compatibility import historical_pickle_boundary

_BASELINE: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures/adapters-before.json").read_text()
)


def _factor(i: int) -> EmissionFactor:
    return EmissionFactor(
        factor_id=f"F{i:03}",
        name=f"Synthetic {i}",
        activity_unit="USD",
        co2e_kg=0.1,
        source="Synthetic reference",
        scope3_category=1,
    )


def _result(i: str, **updates: Any) -> dict[str, Any]:
    return (
        dict(
            line_id=i,
            decision="classify",
            scope3_category=1,
            factor_id="F000",
            confidence=0.9,
            rationale="synthetic response",
        )
        | updates
    )


class _Client:
    def __init__(self, mode: str) -> None:
        self.mode = mode
        self.calls: list[dict[str, Any]] = []
        self.beta = NS(messages=self)

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if self.mode == "exception":
            raise RuntimeError("synthetic request failure")
        ids = [
            x["line_id"]
            for x in json.loads(
                kwargs["messages"][0]["content"]
                .split("<ledger_lines>\n", 1)[1]
                .split("\n</ledger_lines>", 1)[0]
            )
        ]
        rows = [_result(i) for i in ids]
        stop = "end_turn"
        usage: NS | None = NS(
            input_tokens=100,
            output_tokens=20,
            cache_read_input_tokens=50,
            cache_creation_input_tokens=10,
        )
        if self.mode in ["refusal", "max_tokens"]:
            stop = self.mode
        if self.mode == "unknown-factor":
            rows = [_result(i, factor_id="UNKNOWN") for i in ids]
        if self.mode == "sanitize":
            rows = [
                _result(ids[0], decision="exclude", scope3_category=6),
                _result(ids[-1], scope3_category=0, confidence=7, rationale="x" * 600),
            ]
        if self.mode == "duplicate-unknown":
            rows = [_result(ids[0]), _result(ids[0], confidence=0.1), _result("UNKNOWN")]
        if self.mode == "partial":
            rows = [_result(ids[0])]
        if self.mode == "bad-category":
            rows = [_result(ids[0], scope3_category=16)]
        if self.mode == "missing-field":
            rows = [{"line_id": ids[0]}]
        if self.mode == "no-usage":
            usage = None
        if self.mode == "null-tokens":
            usage = NS(input_tokens=None, output_tokens=None)
        text = json.dumps({"results": rows})
        if self.mode == "invalid-json":
            text = "not json"
        if self.mode == "missing-results":
            text = "{}"
        if self.mode == "null-results":
            text = '{"results":null}'
        content = [NS(type="text", text=text)]
        if self.mode == "no-text":
            content = [NS(type="other")]
        return NS(stop_reason=stop, content=content, usage=usage)


@pytest.mark.parametrize("case", _BASELINE["provider_cases"], ids=lambda case: str(case["name"]))
def test_original_provider_requests_results_errors_and_usage(case: dict[str, Any]) -> None:
    client = _Client(case["mode"])
    classifier = LLMClassifier(
        client,
        [_factor(i) for i in range(case["count"])],
        batch_size=case["batch_size"],
        use_fallbacks=case["fallbacks"],
    )
    port: Classifier = classifier
    actual: dict[str, Any]
    try:
        output = port.classify([LedgerLine.model_validate(row) for row in case["lines"]])
    except (RuntimeError, ValueError, KeyError, TypeError) as error:
        actual = {"error": type(error).__name__, "message": str(error)}
    else:
        actual = {"output": {key: value.model_dump(mode="json") for key, value in output.items()}}
    assert actual == case["expected"]
    assert client.calls == case["calls"]
    assert dataclasses.asdict(classifier.usage) == case["usage"]


@pytest.mark.parametrize("case", _BASELINE["ledger_cases"], ids=lambda case: str(case["name"]))
def test_original_ledger_csv_results_and_errors(case: dict[str, Any], tmp_path: Path) -> None:
    path = tmp_path / "ledger.csv"
    path.write_bytes(case["csv"].encode())
    actual: dict[str, Any]
    try:
        rows = read_ledger(path, case["mapping"], case["currency"])
    except OpenScopeError as error:
        actual = {
            "error": type(error).__name__,
            "message": str(error).replace(str(path), "<ledger.csv>"),
        }
    else:
        actual = {"lines": [row.model_dump(mode="json") for row in rows]}
    assert actual == case["expected"]
    assert legacy_ledger__classification_ledger.read_ledger is public.read_ledger is read_ledger


def test_provider_aliases_original_pickles_and_empty_batch() -> None:
    assert public.LLMClassifier is legacy_llm__anthropic.LLMClassifier is LLMClassifier
    assert set(public.__all__).issubset(dir(public))
    for name, payload in _BASELINE["legacy_pickles"].items():
        value = historical_pickle_boundary(payload)
        if value is None:
            continue
        assert type(value) is {"Usage": Usage, "LLMClassifier": LLMClassifier}[name]
        assert type(pickle.loads(pickle.dumps(value))) is type(value)
    client = _Client("normal")
    classifier = LLMClassifier(client, [])
    assert classifier.classify([]) == {}
    assert not client.calls and classifier.usage.requests == 0


def test_sdk_factory_can_use_local_client_without_credentials_or_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import sys

    client = _Client("normal")
    monkeypatch.setitem(sys.modules, "anthropic", NS(Anthropic=lambda: client))
    classifier = LLMClassifier.from_env(
        [_factor(0)], model="synthetic", batch_size=1, use_fallbacks=False
    )
    assert classifier.client is client
    assert classifier.model == "synthetic" and classifier.batch_size == 1
    assert not classifier.use_fallbacks and not client.calls
