"""Independent evidence workflow ordering/failure references without HTTP or SQL."""

import asyncio
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock, Mock

import pytest

from openscope.suppliers.application import evidence
from openscope.suppliers.application.evidence_ports import EvidenceIO, EvidenceStore, StoredEvidence
from openscope.suppliers.application.models import (
    EvidenceContext,
    SupplierFailure,
    SupplierFailureKind,
)


def context() -> tuple[EvidenceContext, Any, Any, Any, Any]:
    store = Mock(spec=EvidenceStore)
    file = SimpleNamespace(
        id="evidence",
        status="clean",
        ciphertext=b"encrypted",
        size_bytes=3,
        sha256="digest",
        media_type="text/plain",
        filename="report.txt",
    )
    row = SimpleNamespace(id=7, tenant_id="tenant")
    quota = SimpleNamespace(size_bytes=10)
    store.active_evidence.return_value = []
    store.mutable_attached.return_value = [file]
    store.quota.return_value = quota
    store.submission_events.return_value = []
    store.add_evidence.return_value = file
    store.evidence_out.return_value = {"id": "evidence"}
    files = Mock(spec=EvidenceIO)
    files.file_limit, files.count_limit, files.request_limit, files.tenant_limit = 100, 2, 200, 1000
    files.validate.return_value = ("report.txt", "text/plain")
    files.encrypt.return_value = b"encrypted"
    files.sha256.return_value = "digest"
    files.token_hex.return_value = "evidence"
    files.decrypt.return_value = b"abc"
    stream = SimpleNamespace(
        filename="report.txt", content_type="text/plain", read=AsyncMock(return_value=b"abc")
    )
    settings = SimpleNamespace(public_demo=False, auth_enabled=True)
    return EvidenceContext(cast(EvidenceStore, store), files, settings), row, file, quota, stream


def test_upload_cross_port_effect_order_and_plaintext_metadata() -> None:
    deps, row, file, quota, stream = context()
    calls = Mock()
    calls.attach_mock(cast(Mock, deps.store), "store")
    calls.attach_mock(cast(Mock, deps.files), "files")
    calls.attach_mock(stream.read, "read")
    assert asyncio.run(evidence.upload(deps, row, stream)) == {"id": "evidence"}
    assert [call[0] for call in calls.mock_calls] == [
        "store.editable",
        "read",
        "files.validate",
        "files.encrypt",
        "store.active_evidence",
        "store.quota",
        "files.token_hex",
        "files.sha256",
        "store.add_evidence",
        "store.event",
        "store.commit",
        "store.evidence_out",
    ]
    stream.read.assert_awaited_once_with(101)
    assert quota.size_bytes == 13
    cast(Mock, deps.store).add_evidence.assert_called_once_with(
        id="evidence",
        request_id=7,
        filename="report.txt",
        media_type="text/plain",
        size_bytes=3,
        sha256="digest",
        ciphertext=b"encrypted",
        status="quarantined",
        scan_result="Awaiting malware scan",
    )


@pytest.mark.parametrize("mode", ["locked", "demo", "shared"])
def test_upload_rejects_before_reading_or_encrypting(mode: str) -> None:
    deps, row, _, quota, stream = context()
    if mode == "locked":
        cast(Mock, deps.store).editable.side_effect = SupplierFailure(
            SupplierFailureKind.CONFLICT, "locked"
        )
    else:
        cast(Any, deps.settings).public_demo = mode == "demo"
        cast(Any, deps.settings).auth_enabled = mode != "shared"
    with pytest.raises(SupplierFailure):
        asyncio.run(evidence.upload(deps, row, stream))
    stream.read.assert_not_awaited()
    cast(Mock, deps.files).encrypt.assert_not_called()
    assert quota.size_bytes == 10


@pytest.mark.parametrize(
    "failure", ["read", "validate", "encrypt", "request-quota", "tenant-quota"]
)
def test_upload_failures_do_not_stage_event_or_commit(failure: str) -> None:
    deps, row, _, quota, stream = context()
    original = RuntimeError("independent failure")
    if failure == "read":
        stream.read.side_effect = original
    elif failure in {"validate", "encrypt"}:
        getattr(deps.files, failure).side_effect = original
    elif failure == "request-quota":
        cast(Any, deps.files).request_limit = 2
    else:
        cast(Any, deps.files).tenant_limit = 12
    with pytest.raises((RuntimeError, SupplierFailure)) as error:
        asyncio.run(evidence.upload(deps, row, stream))
    if failure in {"read", "validate", "encrypt"}:
        assert error.value is original
    else:
        assert (
            isinstance(error.value, SupplierFailure)
            and error.value.kind is SupplierFailureKind.TOO_LARGE
        )
    cast(Mock, deps.store).add_evidence.assert_not_called()
    cast(Mock, deps.store).event.assert_not_called()
    cast(Mock, deps.store).commit.assert_not_called()
    assert quota.size_bytes == 10


def test_upload_creates_missing_quota_at_original_point() -> None:
    deps, row, _, _, stream = context()
    quota = SimpleNamespace(size_bytes=0)
    cast(Mock, deps.store).quota.return_value = None
    cast(Mock, deps.store).add_quota.return_value = quota
    asyncio.run(evidence.upload(deps, row, stream))
    assert quota.size_bytes == 3
    assert [call[0] for call in cast(Mock, deps.store).method_calls] == [
        "editable",
        "active_evidence",
        "quota",
        "add_quota",
        "add_evidence",
        "event",
        "commit",
        "evidence_out",
    ]


@pytest.mark.parametrize("has_quota", [False, True])
def test_withdraw_retains_history_check_before_mutating_quota_and_ciphertext(
    has_quota: bool,
) -> None:
    deps, row, file, quota, _ = context()
    if not has_quota:
        cast(Mock, deps.store).quota.return_value = None
    assert evidence.withdraw(deps, row, "evidence") == {"id": "evidence"}
    assert [call[0] for call in cast(Mock, deps.store).method_calls] == [
        "editable",
        "mutable_attached",
        "submission_events",
        "quota",
        "event",
        "commit",
        "evidence_out",
    ]
    assert file.ciphertext == b"" and file.status == "withdrawn"
    assert quota.size_bytes == (7 if has_quota else 10)


@pytest.mark.parametrize("reason", ["historical", "already-withdrawn"])
def test_withdraw_rejection_does_not_destroy_bytes_or_quota(reason: str) -> None:
    deps, row, file, quota, _ = context()
    if reason == "historical":
        cast(Mock, deps.store).submission_events.return_value = [
            SimpleNamespace(data={"evidence_ids": [file.id]})
        ]
    else:
        file.status = "withdrawn"
    with pytest.raises(SupplierFailure):
        evidence.withdraw(deps, row, file.id)
    assert file.ciphertext == b"encrypted" and quota.size_bytes == 10
    cast(Mock, deps.store).quota.assert_not_called()
    cast(Mock, deps.store).event.assert_not_called()
    cast(Mock, deps.store).commit.assert_not_called()


@pytest.mark.parametrize("status", ["quarantined", "scan_error", "rejected", "withdrawn"])
def test_download_checks_clean_status_before_decryption(status: str) -> None:
    deps, _, file, _, _ = context()
    file.status = status
    with pytest.raises(SupplierFailure, match="scanned-clean"):
        evidence.download(cast(StoredEvidence, file), deps.files)
    cast(Mock, deps.files).decrypt.assert_not_called()


def test_download_clean_only_returns_verified_bytes() -> None:
    deps, _, file, _, _ = context()
    assert evidence.download(file, deps.files) == b"abc"
    cast(Mock, deps.files).decrypt.assert_called_once_with(file)


def test_listing_checks_request_before_streaming_evidence() -> None:
    deps, _, file, _, _ = context()
    cast(Mock, deps.store).list_evidence.return_value = [file]
    assert evidence.files(deps, 7) == [{"id": "evidence"}]
    assert [call[0] for call in cast(Mock, deps.store).method_calls] == [
        "owned",
        "list_evidence",
        "evidence_out",
    ]
