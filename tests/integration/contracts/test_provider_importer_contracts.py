"""Genuine accepted13a references frozen before provider importer extraction/deletion."""

import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from tests.support.contracts.provider_contracts import canonical_probe

_BEFORE: dict[str, Any] = json.loads(
    gzip.decompress(
        (Path(__file__).parent / "fixtures/provider-importers-before.json.gz").read_bytes()
    )
)


@pytest.mark.parametrize("case", _BEFORE["cases"])
def test_accepted_13a_provider_importer_behavior(case: str) -> None:
    assert canonical_probe(case) == _BEFORE["cases"][case]
