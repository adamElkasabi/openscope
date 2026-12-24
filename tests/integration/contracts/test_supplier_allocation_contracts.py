"""Frozen pre-10a complete allocation previews, failures, read order and compatibility."""

import gzip
import inspect
import json
from pathlib import Path
from typing import Any

import pytest

from openscope.infrastructure.persistence.sqlalchemy import (
    supplier_workflows as api__supplier_workflows,
)
from openscope.interfaces.api.schemas import supplier_allocation as allocation_schemas
from openscope.suppliers.domain.allocation import stable_hash
from tests.support.contracts.compatibility import (
    assert_native_signature,
    historical_pickle_boundary,
)
from tests.support.contracts.supplier_allocation import probe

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
    assert getattr(allocation_schemas, name).model_json_schema() == _BASELINE["schemas"][name]


@pytest.mark.parametrize("name", _BASELINE["signatures"])
def test_original_supplier_allocation_signatures(name: str) -> None:
    fn = getattr(api__supplier_workflows, name)
    if name == "prepare":
        signature = inspect.signature(fn)
        assert tuple(signature.parameters) == (
            "session",
            "row",
            "body",
            "lookup",
            "evidence",
            "payload",
        )
        assert signature.parameters["payload"].kind is inspect.Parameter.KEYWORD_ONLY
        assert signature.parameters["payload"].default is inspect.Parameter.empty
    elif name == "save_snapshot":
        assert tuple(inspect.signature(fn).parameters) == (
            "session",
            "parent",
            "lines",
            "analytics_for",
            "name",
        )
    else:
        assert_native_signature(
            "openscope.api.supplier_inventory", name, _BASELINE["signatures"][name]
        )


@pytest.mark.parametrize("case", _BASELINE["hash_cases"])
def test_original_supplier_allocation_stable_hash(case: dict[str, Any]) -> None:
    assert stable_hash(case["value"]) == case["expected"]


def test_original_supplier_allocation_hash_pickle() -> None:
    historical_pickle_boundary(_BASELINE["hash_pickle"], expected=stable_hash)
