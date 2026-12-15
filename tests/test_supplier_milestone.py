"""Controlled supplier lifecycle, independent allocation cases and secure rejection tests."""

from __future__ import annotations

import hashlib
import json
import subprocess
import time
from collections.abc import Iterator
from email.message import EmailMessage
from pathlib import Path
from typing import NoReturn

import pytest
from sqlalchemy import select
from support_resources import release_application_test_resources
from support_suppliers import (
    build_setup,
    headers,
    invite,
    submission,
    upload,
)
from support_types import SupplierSetup

from openscope.api import db
from openscope.api.identity_security import decrypt, deliver_mail
from openscope.api.supplier_evidence import FILE_LIMIT, scan_evidence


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
        db.bind_tenant(s, ua["workspace_id"])
        stored = s.get(db.SupplierEvidence, fid)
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

    monkeypatch.setattr("openscope.api.supplier_evidence.subprocess.run", timeout)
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
    monkeypatch.setattr("openscope.api.supplier_engagement.FILE_COUNT_LIMIT", 1)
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
        db.bind_tenant(s, ua["workspace_id"])
        quota = s.get(db.SupplierQuota, ua["workspace_id"])
        quota.size_bytes = 100 * 1024 * 1024
        s.commit()
    new = invite(a)
    assert upload(p, headers(new)).status_code == 413


def test_submission_revisions_reviews_and_events_are_immutable(setup: SupplierSetup) -> None:
    _, app, a, _, p, ua, _ = setup
    invitation = invite(a)
    h = headers(invitation)
    rid = invitation["id"]
    first = submission([])
    assert p.post("/api/supplier-portal/request", json=first, headers=h).status_code == 200
    row = a.get("/api/supplier-requests").json()[0]
    sid = row["current_submission_id"]
    assert (
        a.post(
            f"/api/supplier-requests/{rid}/review",
            json=dict(decision="accepted", note="No explicit revision supplied"),
        ).status_code
        == 422
    )
    note = dict(
        decision="changes_requested",
        note="Please correct the emissions",
        submission_id=sid,
        expected_version=row["version"],
    )
    assert a.post(f"/api/supplier-requests/{rid}/review", json=note).status_code == 200
    assert (
        p.post(
            "/api/supplier-portal/request", json=submission([], scope1_tco2e=80), headers=h
        ).status_code
        == 200
    )
    assert a.post(f"/api/supplier-requests/{rid}/review", json=note).status_code == 409
    events = a.get(f"/api/supplier-requests/{rid}/history").json()
    revisions = [e for e in events if e["kind"] == "submission"]
    assert [e["data"]["scope1_tco2e"] for e in revisions] == [100, 80]
    assert next(e for e in events if e["kind"] == "review")["actor"] == "supplier-a@example.org"
    with app.state.database.sessions() as s:
        db.bind_tenant(s, ua["workspace_id"])
        e = s.get(db.SupplierEvent, sid)
        e.data = {"forged": True}
        with pytest.raises(ValueError, match="immutable"):
            s.commit()


def test_invitation_mail_encryption_delivery_rotation_and_revocation(
    setup: SupplierSetup, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings, app, a, _, p, ua, _ = setup
    invitation = invite(a, "email")
    h = headers(invitation)
    rid = invitation["id"]
    assert invitation["delivery_status"] == "queued"
    with app.state.database.sessions() as s:
        mail = s.scalar(select(db.MailOutbox))
        assert "token=" not in mail.ciphertext
        assert invitation["portal_path"] in decrypt(settings, mail.ciphertext)
    sent = []

    class SMTP:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        def __enter__(self) -> SMTP:
            return self

        def __exit__(self, *args: object) -> None:
            pass

        def starttls(self, **kwargs: object) -> None:
            sent.append("tls")

        def send_message(self, message: EmailMessage) -> None:
            sent.append(message.get_content())

    monkeypatch.setattr("openscope.api.identity_security.smtplib.SMTP", SMTP)
    assert deliver_mail(app.state.database, settings) == {"sent": 1, "failed": 0}
    assert sent[0] == "tls" and invitation["portal_path"] in sent[1]
    assert any(
        e["kind"] == "invitation.delivered"
        for e in a.get(f"/api/supplier-requests/{rid}/history").json()
    )
    assert a.get("/api/supplier-requests").json()[0]["delivery_status"] == "delivered"
    rotated = a.post(
        f"/api/supplier-requests/{rid}/delivery", json=dict(delivery="email", expires_in_days=10)
    )
    assert rotated.status_code == 200, rotated.text
    assert p.get("/api/supplier-portal/request", headers=h).status_code == 404
    assert p.get("/api/supplier-portal/request", headers=headers(rotated.json())).status_code == 200
    assert a.post(f"/api/supplier-requests/{rid}/revoke").status_code == 200
    assert deliver_mail(app.state.database, settings) == {"sent": 0, "failed": 0}
    assert (
        a.post(f"/api/supplier-requests/{rid}/delivery", json=dict(delivery="manual")).status_code
        == 409
    )


def test_readme_package_runtime_versions_and_fork_links() -> None:
    import tomllib

    from openscope import __version__

    root = Path(__file__).resolve().parents[1]
    readme = (root / "README.md").read_text()
    metadata = tomllib.loads((root / "pyproject.toml").read_text())
    assert __version__ == metadata["project"]["version"] == "0.15.0"
    assert "v0.12" not in readme and "v" + __version__ in readme
    assert "https://github.com/adamElkasabi/openscope/actions/workflows/ci.yml/badge.svg" in readme
    assert "repo=https://github.com/adamElkasabi/openscope" in readme
    assert "SabawoonDaqiq8/openscope/actions" not in readme
    assert "MIT © Sabawoon Daqiq" in readme  # Original attribution is intentionally preserved.


def test_legacy_history_backfill_is_additive_honest_and_idempotent(tmp_path: Path) -> None:
    import sqlite3

    path = tmp_path / "legacy-supplier.db"
    with sqlite3.connect(path) as c:
        c.execute(
            "CREATE TABLE supplier_requests (id INTEGER PRIMARY KEY, tenant_id"
            " VARCHAR(64), supplier VARCHAR(200), email VARCHAR(254), reportin"
            "g_year INTEGER, token_hash VARCHAR(64), expires_at FLOAT, status "
            "VARCHAR(20), submission JSON, review JSON)"
        )
        c.execute(
            "INSERT INTO supplier_requests VALUES (1,?,?,?,?,?,?,?,?,?)",
            (
                "legacy",
                "Legacy supplier",
                "legacy@example.org",
                2025,
                "legacyhash",
                time.time() + 3600,
                "accepted",
                json.dumps({"scope1_tco2e": 100, "submitted_at": "2025-12-31T12:00:00Z"}),
                json.dumps({"note": "Legacy review", "reviewer": "prior@example.org"}),
            ),
        )
    database = db.Database(f"sqlite:///{path}")
    database.backfill_supplier_history()
    with database.sessions() as s:
        rows = s.scalars(select(db.SupplierEvent).order_by(db.SupplierEvent.id)).all()
        assert len(rows) == 2 and all(r.actor == "legacy-import" for r in rows)
        assert rows[0].data["history_import"] == "Only the surviving legacy snapshot was available"
        assert rows[0].data["submitted_at"] == "2025-12-31T12:00:00Z"
        request = s.get(db.SupplierRequest, 1)
        assert request is not None
        assert request.current_submission_id == rows[0].id


def test_pdf_private_download_and_request_byte_quota(
    setup: SupplierSetup, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings, app, a, _, p, ua, _ = setup
    invitation = invite(a)
    h = headers(invitation)
    pdf = b"%PDF-1.4\nSynthetic PDF-shaped scanner fixture\n%%EOF\n"
    result = upload(p, h, pdf, "statement.pdf", "application/pdf")
    assert result.status_code == 201
    monkeypatch.setattr("openscope.api.supplier_engagement.REQUEST_LIMIT", len(pdf))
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

    monkeypatch.setattr("openscope.api.identity_security.smtplib.SMTP", unavailable)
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
