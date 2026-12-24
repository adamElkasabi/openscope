"""Genuine pre-11b references: dual-dialect queries, staging, delivery and evidence flows."""

import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from tests.support.contracts.identity_adapters import mail_probe
from tests.support.contracts.repository_contracts import query_probe
from tests.support.contracts.supplier_evidence_contracts import workflow_probe

_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (Path(__file__).parent / "fixtures/persistence-repositories-before.json.gz").read_bytes()
    )
)


@pytest.mark.parametrize("case", _BASELINE["repositories"], ids=lambda c: c["name"])
def test_pre_edit_repository_sql_staging_and_explicit_transaction_points(
    case: dict[str, Any],
) -> None:
    assert (
        query_probe(case["owner"], case["method"], case["args"], case["kwargs"]) == case["expected"]
    )


@pytest.mark.parametrize("case", _BASELINE["mail"], ids=lambda c: c["name"])
def test_pre_edit_mail_lease_retries_cleanup_delivery_and_audit(case: dict[str, Any]) -> None:
    assert mail_probe(case) == case["expected"]


@pytest.mark.parametrize("case", _BASELINE["evidence"], ids=lambda c: c["name"])
def test_pre_edit_evidence_transactions_quota_versioning_and_scanning(case: dict[str, Any]) -> None:
    assert workflow_probe(case["name"]) == case["expected"]
