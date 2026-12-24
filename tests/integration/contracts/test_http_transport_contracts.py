"""Frozen accepted-11c HTTP contracts, captured independently before production changes."""

import gzip
import json
import pickle
import sys
from pathlib import Path
from typing import Any

import pytest

from tests.support.contracts.compatibility import historical_pickle_boundary
from tests.support.contracts.transport_contracts import (
    compatibility_signature,
    models,
    restore_input,
    wire_probe,
)

_VERSION = "py311" if sys.version_info[:2] == (3, 11) else "py312plus"
_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (Path(__file__).parent / f"fixtures/http-transport-before-{_VERSION}.json.gz").read_bytes()
    )
)
_MODELS = models()


@pytest.mark.parametrize("name", _BASELINE)
def test_frozen_schemas_signature_and_historical_pickles(name: str) -> None:
    model, contract = _MODELS[name], _BASELINE[name]
    assert model.model_json_schema(mode="validation") == contract["validation_schema"]
    assert model.model_json_schema(mode="serialization") == contract["serialization_schema"]
    assert compatibility_signature(model) == contract["signature"]
    historical_pickle_boundary(contract["class_pickle"], expected=model)
    obj = historical_pickle_boundary(contract["instance_pickle"])
    if obj is None:
        return
    assert type(obj) is model
    assert obj.model_dump(mode="json") == contract["cases"][0]["python"]["dump"]
    assert type(pickle.loads(pickle.dumps(obj))) is model


@pytest.mark.parametrize(
    ("name", "case"),
    [(name, case) for name, contract in _BASELINE.items() for case in contract["cases"]],
    ids=[name + ":" + case["name"] for name, c in _BASELINE.items() for case in c["cases"]],
)
def test_frozen_python_and_json_wire_contract(name: str, case: dict[str, Any]) -> None:
    payload = restore_input(case["input"])
    for mode in (False, True):
        assert (
            wire_probe(_MODELS[name], payload, json_input=mode)
            == case["json" if mode else "python"]
        )
