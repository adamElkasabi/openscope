"""Frozen pre-10a complete allocation previews, failures, read order and compatibility."""

import base64
import gzip
import inspect
import json
import pickle
from pathlib import Path
from typing import Any

import pytest
from support_supplier_allocation import probe

from openscope.api import supplier_inventory as api

_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (Path(__file__).parent / "fixtures/supplier-allocation-before.json.gz").read_bytes()
    )
)


@pytest.mark.parametrize("case", _BASELINE["cases"], ids=lambda case: str(case["name"]))
def test_original_supplier_allocation_boundary(case: dict[str, Any]) -> None:
    assert probe(case) == case["expected"]


@pytest.mark.parametrize("name", _BASELINE["schemas"])
def test_original_supplier_allocation_dto_schema(name: str) -> None:
    assert getattr(api, name).model_json_schema() == _BASELINE["schemas"][name]


@pytest.mark.parametrize("name", _BASELINE["signatures"])
def test_original_supplier_allocation_signatures(name: str) -> None:
    assert str(inspect.signature(getattr(api, name))) == _BASELINE["signatures"][name]


@pytest.mark.parametrize("case", _BASELINE["hash_cases"])
def test_original_supplier_allocation_stable_hash(case: dict[str, Any]) -> None:
    assert api.stable_hash(case["value"]) == case["expected"]


def test_original_supplier_allocation_hash_pickle() -> None:
    assert pickle.loads(base64.b64decode(_BASELINE["hash_pickle"])) is api.stable_hash
