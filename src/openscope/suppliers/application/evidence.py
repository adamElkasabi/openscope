"""Evidence orchestration with the original stream, quota, history and commit order."""

from typing import Any

from openscope.suppliers.application.evidence_ports import EvidenceIO, StoredEvidence, Upload
from openscope.suppliers.application.models import (
    EvidenceContext,
    SupplierFailure,
    SupplierFailureKind,
)
from openscope.suppliers.application.ports import SupplierRequest


async def upload(deps: EvidenceContext, row: SupplierRequest, file: Upload) -> dict[str, Any]:
    """Retain original validation/effect order and the caller transaction."""
    deps.store.editable(row)
    if deps.settings.public_demo or not deps.settings.auth_enabled:
        raise SupplierFailure(
            SupplierFailureKind.FORBIDDEN,
            "Evidence uploads require a private authenticated deployment",
        )
    content = await file.read(deps.files.file_limit + 1)
    filename, media_type = deps.files.validate(
        file.filename or "", file.content_type or "", content
    )
    encrypted = deps.files.encrypt(content)
    files = deps.store.active_evidence(row.id)
    if (
        len(files) >= deps.files.count_limit
        or sum(f.size_bytes for f in files) + len(content) > deps.files.request_limit
    ):
        raise SupplierFailure(
            SupplierFailureKind.TOO_LARGE, "Supplier request evidence quota exceeded"
        )
    quota = deps.store.quota(row.tenant_id)
    if quota is None:
        quota = deps.store.add_quota(tenant_id=row.tenant_id, size_bytes=0)
    if quota.size_bytes + len(content) > deps.files.tenant_limit:
        raise SupplierFailure(SupplierFailureKind.TOO_LARGE, "Workspace evidence quota exceeded")
    quota.size_bytes += len(content)
    record = deps.store.add_evidence(
        id=deps.files.token_hex(16),
        request_id=row.id,
        filename=filename,
        media_type=media_type,
        size_bytes=len(content),
        sha256=deps.files.sha256(content),
        ciphertext=encrypted,
        status="quarantined",
        scan_result="Awaiting malware scan",
    )
    deps.store.event(
        row,
        "evidence.uploaded",
        "supplier-capability",
        {"evidence_id": record.id, "sha256": record.sha256, "size_bytes": len(content)},
    )
    deps.store.commit()
    return deps.store.evidence_out(record)


def withdraw(deps: EvidenceContext, row: SupplierRequest, file_id: str) -> dict[str, Any]:
    """Retain original validation/effect order and the caller transaction."""
    deps.store.editable(row)
    file = deps.store.mutable_attached(row, [file_id])[0]
    for old in deps.store.submission_events(row.id):
        if file_id in old.data.get("evidence_ids", []):
            raise SupplierFailure(
                SupplierFailureKind.CONFLICT,
                "Historical submission evidence is retained, not overwritten",
            )
    if file.status == "withdrawn":
        raise SupplierFailure(SupplierFailureKind.CONFLICT, "Evidence already withdrawn")
    quota = deps.store.quota(row.tenant_id)
    if quota:
        quota.size_bytes -= file.size_bytes
    file.status, file.ciphertext = ("withdrawn", b"")
    deps.store.event(
        row,
        "evidence.withdrawn",
        "supplier-capability",
        {"evidence_id": file.id, "sha256": file.sha256},
    )
    deps.store.commit()
    return deps.store.evidence_out(file)


def files(deps: EvidenceContext, request_id: int) -> list[dict[str, Any]]:
    """Check request ownership before streaming the original evidence projection."""
    deps.store.owned(request_id)
    return [deps.store.evidence_out(file) for file in deps.store.list_evidence(request_id)]


def download(file: StoredEvidence, files: "EvidenceIO") -> bytes:
    """Reject non-clean content before decrypting or exposing any bytes."""
    if file.status != "clean":
        raise SupplierFailure(
            SupplierFailureKind.CONFLICT, "Only scanned-clean evidence can be downloaded"
        )
    return files.decrypt(file)
