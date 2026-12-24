"""Frozen pre-10c byte, scanner and complete HTTP/persisted evidence behavior."""

import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from openscope.infrastructure.files import evidence_effects as api__evidence_effects
from tests.support.contracts.compatibility import assert_native_signature
from tests.support.contracts.supplier_evidence_contracts import validate_probe, workflow_probe

_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (Path(__file__).parent / "fixtures/supplier-adapters-before.json.gz").read_bytes()
    )
)


@pytest.mark.parametrize("case", _BASELINE["validation"], ids=lambda case: str(case["name"]))
def test_original_file_validation(case: dict[str, Any]) -> None:
    assert validate_probe(case) == case["expected"]


@pytest.mark.parametrize("case", _BASELINE["workflows"], ids=lambda case: str(case["name"]))
def test_original_evidence_workflow(case: dict[str, Any]) -> None:
    assert workflow_probe(case["name"]) == case["expected"]


@pytest.mark.parametrize("name", _BASELINE["signatures"])
def test_original_evidence_helper_signature(name: str) -> None:
    assert_native_signature("openscope.api.supplier_evidence", name, _BASELINE["signatures"][name])


def test_original_evidence_limits() -> None:
    assert {
        name: getattr(api__evidence_effects, name) for name in _BASELINE["limits"]
    } == _BASELINE["limits"]
