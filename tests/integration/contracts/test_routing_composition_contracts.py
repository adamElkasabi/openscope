"""Immutable accepted-12b HTTP/schema/order references, captured before 12c extraction."""

import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from tests.support.contracts.routing_contracts import canonical_probe

_BEFORE: dict[str, Any] = json.loads(
    gzip.decompress(
        (Path(__file__).parent / "fixtures/routing-composition-before.json.gz").read_bytes()
    )
)


@pytest.mark.parametrize("case", _BEFORE)
def test_accepted_12b_routing_composition_contract(case: str) -> None:
    assert canonical_probe(case) == _BEFORE[case]
