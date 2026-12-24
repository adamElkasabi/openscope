"""Genuine accepted-11b Service SQL/transaction/result references captured before extraction."""

import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from tests.support.contracts.service_contracts import service_probe

_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (Path(__file__).parent / "fixtures/service-orchestration-before.json.gz").read_bytes()
    )
)


@pytest.mark.parametrize("mode", _BASELINE)
def test_original_service_result_sql_commit_rollback_and_persisted_rows(mode: str) -> None:
    # Normalize only JSON shape (e.g. enums and serializable domain numeric types).
    actual = json.loads(json.dumps(service_probe(mode), sort_keys=True, default=str))
    assert actual == _BASELINE[mode]
