"""Original supplier lifecycle HTTP tests, relocated without changed assertions."""

from __future__ import annotations

from collections.abc import Iterator
from email.message import EmailMessage
from pathlib import Path

import pytest
from sqlalchemy import select

from openscope.infrastructure.persistence.sqlalchemy import models as db__models
from openscope.infrastructure.persistence.sqlalchemy import sessions as db__sessions
from openscope.infrastructure.security.identity_effects import decrypt
from openscope.infrastructure.workers.mail import deliver_mail
from tests.support.builders.suppliers import build_setup, headers, invite, submission
from tests.support.contracts.types import SupplierSetup
from tests.support.framework.resources import release_application_test_resources


@pytest.fixture
def setup(tmp_path: Path) -> Iterator[SupplierSetup]:
    try:
        yield build_setup(tmp_path)
    finally:
        release_application_test_resources()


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
        db__sessions.bind_tenant(s, ua["workspace_id"])
        e = s.get(db__models.SupplierEvent, sid)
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
        mail = s.scalar(select(db__models.MailOutbox))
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

    monkeypatch.setattr("openscope.infrastructure.mail.smtp.smtplib.SMTP", SMTP)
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
