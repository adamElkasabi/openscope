"""Genuine pre-13a I/O bytes/errors/iteration/schema references, not migrated expectations."""

import gzip
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from tests.support.contracts.io_contracts import canonical_probe

_FIXTURE: dict[str, Any] = json.loads(
    gzip.decompress((Path(__file__).parent / "fixtures/io-closure-before.json.gz").read_bytes())
)
_BEFORE: dict[str, Any] = {
    **_FIXTURE["common"],
    **_FIXTURE["python_specific"][f"{sys.version_info.major}.{sys.version_info.minor}"],
}


@pytest.mark.parametrize("case", _BEFORE)
def test_accepted_12c_io_behavior(case: str) -> None:
    assert canonical_probe(case) == _BEFORE[case]
