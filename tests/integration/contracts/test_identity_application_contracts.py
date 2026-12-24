"""Full pre-9b HTTP responses and persisted workflow effects remain unchanged."""

import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from tests.support.contracts.identity_workflows import probe

_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (Path(__file__).parent / "fixtures/identity-application-before.json.gz").read_bytes()
    )
)


@pytest.mark.parametrize("case", _BASELINE["cases"], ids=lambda case: str(case["name"]))
def test_original_complete_identity_workflow(case: dict[str, Any]) -> None:
    assert probe(case) == case["expected"]
