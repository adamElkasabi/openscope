"""Complete pre-10b supplier HTTP responses and persisted lifecycle/snapshot effects."""

import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from openscope.interfaces.api.schemas import supplier_engagement as schemas
from tests.support.contracts.compatibility import assert_native_signature
from tests.support.contracts.supplier_workflows import probe

_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (Path(__file__).parent / "fixtures/supplier-application-before.json.gz").read_bytes()
    )
)


@pytest.mark.parametrize("case", _BASELINE["cases"], ids=lambda case: str(case["name"]))
def test_original_supplier_application_workflow(case: dict[str, Any]) -> None:
    assert probe(case) == case["expected"]


@pytest.mark.parametrize("name", _BASELINE["schemas"])
def test_original_supplier_workflow_dto_schema(name: str) -> None:
    assert getattr(schemas, name).model_json_schema() == _BASELINE["schemas"][name]


@pytest.mark.parametrize("name", _BASELINE["signatures"])
def test_original_supplier_workflow_helper_signature(name: str) -> None:
    assert_native_signature(
        "openscope.api.supplier_engagement", name, _BASELINE["signatures"][name]
    )
