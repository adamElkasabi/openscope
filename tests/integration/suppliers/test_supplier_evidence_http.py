"""Original supplier evidence/mail integration assertions, relocated without rewrites."""

from __future__ import annotations

import hashlib
import json
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import NoReturn

import pytest

from openscope.infrastructure.files.evidence_effects import FILE_LIMIT
from openscope.infrastructure.persistence.sqlalchemy import models as db__models
from openscope.infrastructure.persistence.sqlalchemy import sessions as db__sessions
from openscope.infrastructure.workers.mail import deliver_mail
from openscope.infrastructure.workers.scanning import scan_evidence
from tests.support.builders.suppliers import build_setup, headers, invite, submission, upload
from tests.support.contracts.types import SupplierSetup
from tests.support.framework.resources import release_application_test_resources


@pytest.fixture
def setup(tmp_path: Path) -> Iterator[SupplierSetup]:
    try:
        yield build_setup(tmp_path)
    finally:
        release_application_test_resources()


def test_quarantine_encryption_clean_download_and_capability_isolation(
    setup: SupplierSetup,
) -> None:
    settings, app, a, b, p, ua, _ = setup
    invitation = invite(a)
    h = headers(invitation)
    rid = invitation["id"]
    r = upload(p, h)
    assert r.status_code == 201, r.text
    file = r.json()
    fid = file["id"]
    assert file["sha256"] == hashlib.sha256(b"Annual audited emissions statement").hexdigest()
    assert file["status"] == "quarantined"
    assert a.get(f"/api/supplier-requests/{rid}/evidence/{fid}/download").status_code == 409
    assert p.get(f"/api/supplier-portal/evidence/{fid}/download", headers=h).status_code == 409
    assert (
        p.post("/api/supplier-portal/request", json=submission([fid]), headers=h).status_code == 409
    )
    with app.state.database.sessions() as s:
        db__sessions.bind_tenant(s, ua["workspace_id"])
        stored = s.get(db__models.SupplierEvidence, fid)
        assert b"Annual audited" not in stored.ciphertext
    assert scan_evidence(app.state.database, settings, ua["workspace_id"])["clean"] == 1
    r = a.get(f"/api/supplier-requests/{rid}/evidence/{fid}/download")
    assert r.content == b"Annual audited emissions statement"
    assert (
        "attachment" in r.headers["content-disposition"]
        and r.headers["cache-control"] == "no-store"
    )
    assert r.headers["content-security-policy"].startswith("sandbox")
    assert b.get(f"/api/supplier-requests/{rid}/evidence").status_code == 404
    other = invite(b)
    assert (
        p.get(f"/api/supplier-portal/evidence/{fid}/download", headers=headers(other)).status_code
        == 404
    )
    assert p.get(f"/api/supplier-portal/evidence/{fid}/download").status_code == 401
    assert a.post(f"/api/supplier-requests/{rid}/revoke").status_code == 200
    assert p.get(f"/api/supplier-portal/evidence/{fid}/download", headers=h).status_code == 404
    assert a.get(f"/api/supplier-requests/{rid}/evidence/{fid}/download").status_code == 200


@pytest.mark.parametrize(
    "name,kind,content,status",
    [
        ("../report.txt", "text/plain", b"valid text", 422),
        ("report.html", "text/html", b"<script>x</script>", 415),
        ("report.pdf", "application/pdf", b"not a pdf", 422),
        ("report.txt", "text/plain", b"\x00binary", 422),
        ("report.txt", "text/plain", b"<svg>active content</svg>", 422),
        ("report.txt", "application/pdf", b"plain text", 415),
        ("report.exe", "application/octet-stream", b"MZbad", 415),
        ("report.txt", "text/plain", b"", 413),
        ("report.txt", "text/plain", b"x" * (FILE_LIMIT + 1), 413),
    ],
)
def test_type_name_content_and_size_limits(
    setup: SupplierSetup, name: str, kind: str, content: bytes, status: int
) -> None:
    _, _, a, _, p, _, _ = setup
    h = headers(invite(a))
    assert upload(p, h, content, name, kind).status_code == status


def test_preparse_chunked_body_limit(setup: SupplierSetup) -> None:
    _, _, a, _, p, _, _ = setup
    h = headers(invite(a))

    def chunks() -> Iterator[bytes]:
        for _ in range(7):
            yield b"x" * (1024 * 1024)

    r = p.post(
        "/api/supplier-portal/evidence",
        headers={**h, "Content-Type": "multipart/form-data; boundary=x"},
        content=chunks(),
    )
    assert r.status_code == 413


def test_scanner_malware_errors_timeout_and_missing_config_fail_closed(
    setup: SupplierSetup, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings, app, a, _, p, ua, _ = setup
    h = headers(invite(a))
    file = upload(p, h, b"EICAR test signature, test scanner only").json()
    assert scan_evidence(app.state.database, settings, ua["workspace_id"])["rejected"] == 1
    assert (
        p.get(f"/api/supplier-portal/evidence/{file['id']}/download", headers=h).status_code == 409
    )
    good = upload(p, h, b"Content for failed scanning").json()

    def timeout(*args: object, **kwargs: object) -> NoReturn:
        raise subprocess.TimeoutExpired("scanner", 45)

    monkeypatch.setattr("openscope.infrastructure.files.supplier_scanner.subprocess.run", timeout)
    assert scan_evidence(app.state.database, settings, ua["workspace_id"])["scan_error"] == 1
    assert (
        p.get(f"/api/supplier-portal/evidence/{good['id']}/download", headers=h).status_code == 409
    )
    settings.evidence_scanner = None
    with pytest.raises(ValueError, match="absolute executable"):
        scan_evidence(app.state.database, settings, ua["workspace_id"])


def test_request_and_tenant_quotas_withdrawal_and_history_retention(
    setup: SupplierSetup, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings, app, a, _, p, ua, _ = setup
    invitation = invite(a)
    h = headers(invitation)
    monkeypatch.setattr("openscope.infrastructure.files.evidence_effects.FILE_COUNT_LIMIT", 1)
    one = upload(p, h).json()
    assert upload(p, h).status_code == 413
    assert (
        p.post(f"/api/supplier-portal/evidence/{one['id']}/withdraw", headers=h).status_code == 200
    )
    two = upload(p, h).json()
    assert "id" in two
    assert scan_evidence(app.state.database, settings, ua["workspace_id"])["clean"] == 1
    assert (
        p.post("/api/supplier-portal/request", json=submission([two["id"]]), headers=h).status_code
        == 200
    )
    row = a.get("/api/supplier-requests").json()[0]
    assert (
        a.post(
            f"/api/supplier-requests/{row['id']}/review",
            json=dict(
                decision="changes_requested",
                note="Please correct the boundary",
                expected_version=row["version"],
                submission_id=row["current_submission_id"],
            ),
        ).status_code
        == 200
    )
    assert (
        p.post(f"/api/supplier-portal/evidence/{two['id']}/withdraw", headers=h).status_code == 409
    )
    with app.state.database.sessions() as s:
        db__sessions.bind_tenant(s, ua["workspace_id"])
        quota = s.get(db__models.SupplierQuota, ua["workspace_id"])
        quota.size_bytes = 100 * 1024 * 1024
        s.commit()
    new = invite(a)
    assert upload(p, headers(new)).status_code == 413


def test_pdf_private_download_and_request_byte_quota(
    setup: SupplierSetup, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings, app, a, _, p, ua, _ = setup
    invitation = invite(a)
    h = headers(invitation)
    pdf = b"%PDF-1.4\nSynthetic PDF-shaped scanner fixture\n%%EOF\n"
    result = upload(p, h, pdf, "statement.pdf", "application/pdf")
    assert result.status_code == 201
    monkeypatch.setattr("openscope.infrastructure.files.evidence_effects.REQUEST_LIMIT", len(pdf))
    assert upload(p, h).status_code == 413
    assert scan_evidence(app.state.database, settings, ua["workspace_id"])["clean"] == 1
    downloaded = p.get(
        "/api/supplier-portal/evidence/" + result.json()["id"] + "/download", headers=h
    )
    assert downloaded.content == pdf
    assert downloaded.headers["content-type"] == "application/pdf"


def test_email_failure_history_and_requeue_do_not_leak_or_deliver_old_links(
    setup: SupplierSetup, monkeypatch: pytest.MonkeyPatch
) -> None:
    import smtplib

    settings, app, a, _, p, ua, _ = setup
    invitation = invite(a, "email")

    def unavailable(*args: object, **kwargs: object) -> NoReturn:
        raise smtplib.SMTPException("test transport is unavailable")

    monkeypatch.setattr("openscope.infrastructure.mail.smtp.smtplib.SMTP", unavailable)
    assert deliver_mail(app.state.database, settings) == {"sent": 0, "failed": 1}
    rid = invitation["id"]
    assert a.get("/api/supplier-requests").json()[0]["delivery_status"] == "retrying"
    history = a.get(f"/api/supplier-requests/{rid}/history").json()
    assert any(e["kind"] == "invitation.delivery_failed" for e in history)
    assert "token=" not in json.dumps(history)
    rotated = a.post(f"/api/supplier-requests/{rid}/delivery", json={"delivery": "manual"})
    assert rotated.status_code == 200
    assert p.get("/api/supplier-portal/request", headers=headers(invitation)).status_code == 404
    assert deliver_mail(app.state.database, settings) == {"sent": 0, "failed": 0}
