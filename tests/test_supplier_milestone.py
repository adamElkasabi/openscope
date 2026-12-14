"""Controlled supplier lifecycle, independent allocation cases and secure rejection tests."""

from __future__ import annotations

import hashlib
import json
import subprocess
import time
from collections.abc import Iterator
from email.message import EmailMessage
from pathlib import Path
from typing import Any, NoReturn

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import select
from support_assertions import json_object
from support_identity import register
from support_types import ApiResponse, JsonObject, SupplierSetup

from openscope.api import db
from openscope.api.app import create_app
from openscope.api.identity_security import decrypt, deliver_mail
from openscope.api.settings import Settings
from openscope.api.supplier_evidence import FILE_LIMIT, scan_evidence


def build_setup(
    tmp_path: Path, db_url: str | None = None, prefix: str = "supplier"
) -> SupplierSetup:

    scanner = tmp_path / "fake-clamscan"
    # Test-only transport: deterministic process exercising clamscan's contract, NOT real AV.
    scanner.write_text(
        "#!/usr/bin/env python3\nimport pathlib,sys\ndata=pathlib.Path(sys.a"
        'rgv[-1]).read_bytes()\nsys.exit(1 if b"EICAR" in data else 0)\n'
    )
    scanner.chmod(0o700)
    factors = tmp_path / "reference.csv"
    factors.write_text(
        "factor_id,name,activity_unit,co2e_kg,gwp_basis,scope,scope3_categ"
        "ory,status,source,year\nSUPPLIER-TEST,Synthetic prior estimate,kg,"
        "5,AR6,3,1,custom,Independent synthetic case,2025\n"
    )
    settings = Settings(
        datasets=[],
        factor_files=[factors],
        db_url=db_url or f"sqlite:///{tmp_path}/supplier.db",
        cookie_secure=False,
        registration_enabled=True,
        require_mfa=False,
        require_verified_email=False,
        security_key=Fernet.generate_key().decode(),
        public_url="https://customer.example",
        smtp_host="smtp.example",
        mail_from="noreply@example.org",
        evidence_scanner=str(scanner),
    )
    app = create_app(settings)
    a, b, p = TestClient(app), TestClient(app), TestClient(app)
    ua = register(a, f"{prefix}-a@example.org")
    ub = register(b, f"{prefix}-b@example.org")
    return settings, app, a, b, p, ua, ub


@pytest.fixture
def setup(tmp_path: Path) -> SupplierSetup:
    return build_setup(tmp_path)


def invite(a: TestClient, delivery: str = "manual") -> JsonObject:
    r = a.post(
        "/api/supplier-requests",
        json=dict(
            supplier="Steel Ltd",
            email="supplier@example.org",
            reporting_year=2025,
            delivery=delivery,
        ),
    )
    assert r.status_code == 201, r.text
    return json_object(r)


def headers(invitation: JsonObject) -> dict[str, str]:
    return {"Authorization": "Bearer " + invitation["portal_path"].split("token=")[1]}


def upload(
    p: TestClient,
    h: dict[str, str],
    content: bytes = b"Annual audited emissions statement",
    name: str = "report.txt",
    kind: str = "text/plain",
) -> ApiResponse:
    return p.post("/api/supplier-portal/evidence", headers=h, files={"file": (name, content, kind)})


def submission(file_ids: list[int] | None = None, **kwargs: Any) -> JsonObject:
    data = dict(
        scope1_tco2e=100,
        scope2_location_tco2e=20,
        scope2_market_tco2e=10,
        scope3_tco2e=500,
        methodology="GHG Protocol, all company operating sites",
        contact_name="Supplier representative",
        period_start="2025-01-01",
        period_end="2025-12-31",
        boundary_description="All production facilities and shared offices",
        evidence_ids=file_ids or [],
        assured=True,
        reported_gwp_set="AR6",
    )
    data.update(kwargs)
    return data


def accepted(setup: SupplierSetup) -> tuple[JsonObject, dict[str, str], JsonObject, JsonObject]:
    settings, app, a, b, p, ua, ub = setup
    invitation = invite(a)
    h = headers(invitation)
    r = upload(p, h)
    assert r.status_code == 201, r.text
    file = r.json()
    assert scan_evidence(app.state.database, settings, ua["workspace_id"]) == {
        "clean": 1,
        "rejected": 0,
        "scan_error": 0,
    }
    r = p.post("/api/supplier-portal/request", json=submission([file["id"]]), headers=h)
    assert r.status_code == 200, r.text
    row = a.get("/api/supplier-requests").json()[0]
    r = a.post(
        f"/api/supplier-requests/{row['id']}/review",
        json=dict(
            decision="accepted",
            note="Boundaries and uploaded evidence reviewed",
            expected_version=row["version"],
            submission_id=row["current_submission_id"],
        ),
    )
    assert r.status_code == 200, r.text
    return invitation, h, file, json_object(r)


def inventory(a: TestClient) -> JsonObject:
    # Independent existing estimate: 10 kg quantity × 5 kgCO2e/kg = 50 kg = .05 t.
    csv = (
        "activity_id,description,quantity,unit,scope,scope3_category,facto"
        "r_id,supplier\nold,Existing supplier estimate,10,kg,3,1,S3-PAPER-K"
        "G,Steel Ltd\n"
    )
    # Use a known bundled sample factor selected through the real API, not assumed ID.
    factors = a.get("/api/factors", params={"scope": 3, "limit": 2000}).json()["items"]
    f = next(f for f in factors if f["activity_unit"] == "kg" and f["scope3_category"] == 1)
    csv = csv.replace("S3-PAPER-KG", f["factor_id"])
    r = a.post(
        "/api/inventories",
        files={"file": ("base.csv", csv, "text/csv")},
        data=dict(name="Supplier baseline", reporting_year="2025"),
    )
    assert r.status_code == 201, r.text
    return json_object(r)


def allocation(inv_id: int, submission_id: int) -> JsonObject:
    return dict(
        inventory_id=inv_id,
        submission_id=submission_id,
        category=1,
        allocation_share=0.1,
        allocation_basis="Customer purchased 10% of annual output; reconciled invoice schedule",
        goods_boundary="Purchased steel, cradle-to-gate boundary reviewed",
        period_start="2025-01-01",
        period_end="2025-12-31",
        scope2_basis="location_based",
        include_supplier_scope3=False,
        upstream_boundary_note=(
            "Supplier upstream excluded from this allocation; covered separately and reconciled"
        ),
        replace_activity_ids=["old"],
        approval_note="Replace the prior supplier estimate after review",
    )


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


def test_allocation_preview_replacement_duplicate_guard_and_reversal(setup: SupplierSetup) -> None:
    _, _, a, b, _, _, _ = setup
    invitation, _, _, row = accepted(setup)
    rid = row["id"]
    original = inventory(a)
    iid = original["id"]
    body = allocation(iid, row["current_submission_id"])
    before = a.get(f"/api/inventories/{iid}").json()
    preview = a.post(f"/api/supplier-requests/{rid}/incorporation/preview", json=body)
    assert preview.status_code == 200, preview.text
    # Independent reference: (100 + 20) × .1 = 12 t, regardless of assurance checkbox.
    assert preview.json()["allocated_tco2e"] == 12
    assert preview.json()["added"]["result"]["data_quality_score"] == 3
    assert preview.json()["added"]["result"]["method"] == "estimated"
    assert a.get(f"/api/inventories/{iid}").json() == before
    assert (
        b.post(f"/api/supplier-requests/{rid}/incorporation/preview", json=body).status_code == 404
    )
    applied = a.post(
        f"/api/supplier-requests/{rid}/incorporation",
        json={**body, "preview_token": preview.json()["preview_token"]},
    )
    assert applied.status_code == 201, applied.text
    result = applied.json()
    new_id = result["inventory_id"]
    assert new_id != iid and a.get(f"/api/inventories/{iid}").json() == before
    lines = a.get(f"/api/inventories/{new_id}/lines").json()
    assert len(lines) == 1 and lines[0]["co2e_kg"] == 12000
    assert a.get(f"/api/inventories/{new_id}").json()["total_tco2e"] == 12
    assert a.delete(f"/api/inventories/{iid}").status_code == 409
    assert a.delete(f"/api/inventories/{new_id}").status_code == 409
    assert (
        a.post(
            f"/api/supplier-requests/{rid}/incorporation",
            json={**body, "preview_token": preview.json()["preview_token"]},
        ).status_code
        == 409
    )
    changed = {**body, "inventory_id": new_id, "replace_activity_ids": []}
    assert (
        a.post(f"/api/supplier-requests/{rid}/incorporation/preview", json=changed).status_code
        == 409
    )
    reversed = a.post(
        f"/api/supplier-requests/{rid}/incorporation/reverse",
        json=dict(
            inventory_id=new_id,
            incorporation_event_id=result["incorporation_event_id"],
            reason="Allocation evidence was revised after approval",
        ),
    )
    assert reversed.status_code == 201, reversed.text
    restored_id = reversed.json()["inventory_id"]
    restored = a.get(f"/api/inventories/{restored_id}/lines").json()
    baseline = a.get(f"/api/inventories/{iid}/lines").json()
    assert restored == baseline
    assert a.get(f"/api/inventories/{new_id}").json()["total_tco2e"] == 12
    assert (
        a.post(
            f"/api/supplier-requests/{rid}/incorporation/reverse",
            json=dict(
                inventory_id=restored_id,
                incorporation_event_id=result["incorporation_event_id"],
                reason="Duplicate reversal must be rejected",
            ),
        ).status_code
        == 409
    )


@pytest.mark.parametrize(
    "field,value,status",
    [
        ("allocation_share", 0, 422),
        ("allocation_share", 1.1, 422),
        ("category", 15, 422),
        ("period_end", "2025-06-30", 422),
        ("scope2_basis", "bogus", 422),
        ("replace_activity_ids", ["missing"], 422),
        ("replace_activity_ids", ["old", "old"], 422),
        ("submission_id", 999999, 409),
        ("allocation_basis", "", 422),
    ],
)
def test_incorporation_invalid_boundaries_and_allocations(
    setup: SupplierSetup, field: str, value: object, status: int
) -> None:
    _, _, a, _, _, _, _ = setup
    _, _, _, row = accepted(setup)
    inv = inventory(a)
    body = allocation(inv["id"], row["current_submission_id"])
    body[field] = value
    r = a.post(f"/api/supplier-requests/{row['id']}/incorporation/preview", json=body)
    assert r.status_code == status, r.text


def test_stale_preview_and_market_scope3_selection(setup: SupplierSetup) -> None:
    _, _, a, _, _, _, _ = setup
    _, _, _, row = accepted(setup)
    inv = inventory(a)
    rid = row["id"]
    body = allocation(inv["id"], row["current_submission_id"])
    token = a.post(f"/api/supplier-requests/{rid}/incorporation/preview", json=body).json()[
        "preview_token"
    ]
    body["scope2_basis"] = "market_based"
    body["include_supplier_scope3"] = True
    r = a.post(f"/api/supplier-requests/{rid}/incorporation", json={**body, "preview_token": token})
    assert r.status_code == 409
    preview = a.post(f"/api/supplier-requests/{rid}/incorporation/preview", json=body)
    assert preview.json()["allocated_tco2e"] == 61  # (100 + 10 + 500) × .1, once only


def test_no_evidence_and_legacy_period_cannot_reach_inventory(setup: SupplierSetup) -> None:
    _, _, a, _, p, _, _ = setup
    invitation = invite(a)
    h = headers(invitation)
    rid = invitation["id"]
    payload = submission([])
    payload.pop("period_start")
    payload.pop("period_end")
    payload.pop("boundary_description")
    assert p.post("/api/supplier-portal/request", json=payload, headers=h).status_code == 200
    row = a.get("/api/supplier-requests").json()[0]
    assert (
        a.post(
            f"/api/supplier-requests/{rid}/review",
            json=dict(decision="accepted", note="Legacy review without inventory approval"),
        ).status_code
        == 200
    )
    inv = inventory(a)
    body = allocation(inv["id"], row["current_submission_id"])
    assert (
        a.post(f"/api/supplier-requests/{rid}/incorporation/preview", json=body).status_code == 422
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


def test_gwp_mismatch_rejected_without_inventing_aggregate_conversion(setup: SupplierSetup) -> None:
    settings, app, a, b, p, ua, ub = setup
    _, _, _, row = accepted(setup)
    inv = inventory(a)
    with app.state.database.sessions() as s:
        db.bind_tenant(s, ua["workspace_id"])
        i = s.get(db.Inventory, inv["id"])
        i.gwp_set = "AR5"
        s.commit()
    r = a.post(
        f"/api/supplier-requests/{row['id']}/incorporation/preview",
        json=allocation(inv["id"], row["current_submission_id"]),
    )
    assert r.status_code == 422 and "GWP" in r.text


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
