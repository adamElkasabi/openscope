from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor
from email.message import EmailMessage
from pathlib import Path

import pyotp
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import select
from support_types import ApiResponse, IdentitySetup

from openscope.bootstrap import create_app as create_app
from openscope.infrastructure.persistence.sqlalchemy import database as db__database
from openscope.infrastructure.persistence.sqlalchemy import models as db__models
from openscope.infrastructure.persistence.sqlalchemy.identity_actions import throttle as throttle
from openscope.infrastructure.security.identity_effects import decrypt as decrypt
from openscope.infrastructure.security.passwords import password_matches as password_matches
from openscope.infrastructure.system.settings import Settings as Settings
from openscope.infrastructure.workers.mail import deliver_mail as deliver_mail
from openscope.interfaces.api.middleware.authentication import COOKIE as COOKIE
from openscope.interfaces.cli.manage import provision as provision

PASSWORD = "Independent secure password 123"


@pytest.fixture
def setup(tmp_path: Path) -> IdentitySetup:
    settings = Settings(
        db_url=f"sqlite:///{tmp_path / 'identity.db'}",
        datasets=[],
        cookie_secure=False,
        security_key=Fernet.generate_key().decode(),
        public_url="https://openscope.test",
        smtp_host="smtp.example.test",
        mail_from="identity@example.test",
    )
    app = create_app(settings)
    database = app.state.database
    provision(database, email="admin@example.test", workspace="Private", password=PASSWORD)
    return settings, app, database, TestClient(app)


def login(
    client: TestClient,
    email: str = "admin@example.test",
    password: str = PASSWORD,
    code: str | None = None,
) -> ApiResponse:
    return client.post(
        "/api/auth/login", json={"email": email, "password": password, "totp_code": code}
    )


def enroll(client: TestClient) -> tuple[str, list[str]]:
    r = client.post("/api/auth/mfa/setup", json={"current_password": PASSWORD})
    assert r.status_code == 200, r.text
    secret = r.json()["secret"]
    r = client.post("/api/auth/mfa/confirm", json={"code": pyotp.TOTP(secret).now()})
    assert r.status_code == 200, r.text
    return secret, r.json()["recovery_codes"]


def mail_token(database: db__database.Database, settings: Settings) -> str:
    with database.sessions() as s:
        row = s.scalar(select(db__models.MailOutbox).order_by(db__models.MailOutbox.id.desc()))
        assert row is not None
        body = decrypt(settings, row.ciphertext)
        match = re.search(r"token=([A-Za-z0-9_-]+)", body)
        assert match is not None
        return match.group(1)


def test_defaults_and_explicit_shared_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    assert Settings().auth_enabled and not Settings().registration_enabled
    assert Settings().require_mfa and Settings().require_verified_email
    for key in ("OPENSCOPE_AUTH_ENABLED", "OPENSCOPE_ALLOW_SHARED_MODE", "OPENSCOPE_PUBLIC_DEMO"):
        monkeypatch.delenv(key, raising=False)
    assert Settings.from_env().auth_enabled
    monkeypatch.setenv("OPENSCOPE_AUTH_ENABLED", "0")
    with pytest.raises(ValueError, match="ALLOW_SHARED_MODE"):
        Settings.from_env()
    monkeypatch.setenv("OPENSCOPE_PUBLIC_DEMO", "1")
    assert not Settings.from_env().auth_enabled


def test_provisioning_mfa_encryption_replay_and_recovery_codes(setup: IdentitySetup) -> None:
    settings, app, database, c = setup
    assert (
        c.post(
            "/api/auth/register",
            json={"email": "nobody@example.test", "password": PASSWORD, "workspace": "No"},
        ).status_code
        == 403
    )
    assert login(c).status_code == 200
    old_cookie = c.cookies[COOKIE]
    assert c.get("/api/inventories").status_code == 403  # enrolled before confidential access
    assert c.post("/api/auth/mfa/setup", json={"current_password": "bad"}).status_code == 401
    secret, recovery = enroll(c)
    assert len(recovery) == 10 and len(set(recovery)) == 10
    assert c.get("/api/inventories").status_code == 200
    with database.sessions() as s:
        user = s.scalar(select(db__models.User))
        assert user is not None
        assert user.mfa_ciphertext != secret
        assert secret not in user.mfa_ciphertext
        assert recovery[0] not in str(user.recovery_hashes)
        assert user.email_verified
    attacker = TestClient(app)
    attacker.cookies.set(COOKIE, old_cookie)
    assert attacker.get("/api/inventories").status_code == 401
    assert login(attacker).status_code == 401
    assert login(attacker, code=pyotp.TOTP(secret).now()).status_code == 401  # time-step replay
    assert login(attacker, code=recovery[0]).status_code == 200
    assert login(TestClient(app), code=recovery[0]).status_code == 401
    events = c.get("/api/auth/events").json()
    assert any(e["event"] == "mfa.enrolled" for e in events)
    assert secret not in str(events) and recovery[0] not in str(events)


def test_recovery_single_use_requires_mfa_and_revokes_sessions(setup: IdentitySetup) -> None:
    settings, app, database, c = setup
    login(c)
    _, codes = enroll(c)
    old_cookie = c.cookies[COOKIE]
    known = c.post("/api/auth/recovery/request", json={"email": "admin@example.test"})
    unknown = c.post("/api/auth/recovery/request", json={"email": "missing@example.test"})
    assert known.status_code == unknown.status_code == 202 and known.json() == unknown.json()
    token = mail_token(database, settings)
    with database.sessions() as s:
        action = s.scalar(select(db__models.ActionToken))
        assert action is not None
        assert action.token_hash != token
        mail = s.scalar(select(db__models.MailOutbox))
        assert mail is not None
        assert token not in mail.ciphertext
    payload = {"token": token, "new_password": "New independent password 456"}
    assert c.post("/api/auth/recovery/complete", json=payload).status_code == 401
    assert (
        c.post("/api/auth/recovery/complete", json={**payload, "totp_code": codes[0]}).status_code
        == 200
    )
    assert (
        c.post("/api/auth/recovery/complete", json={**payload, "totp_code": codes[1]}).status_code
        == 400
    )
    c.cookies.clear()
    c.cookies.set(COOKIE, old_cookie)
    assert c.get("/api/inventories").status_code == 401
    assert login(c, password=payload["new_password"], code=codes[1]).status_code == 200
    assert login(TestClient(app), code=codes[2]).status_code == 401


def test_verification_and_admin_invitation_no_password_in_email(setup: IdentitySetup) -> None:
    settings, app, database, c = setup
    settings.registration_enabled = True
    r = c.post(
        "/api/auth/register",
        json={"email": "new@example.test", "password": PASSWORD, "workspace": "New company"},
    )
    assert r.status_code == 201 and r.json() == {"verification_required": True}
    assert COOKIE not in c.cookies
    assert login(c, email="new@example.test").status_code == 401
    token = mail_token(database, settings)
    assert c.post("/api/auth/verification/complete", json={"token": token}).status_code == 200
    assert c.post("/api/auth/verification/complete", json={"token": token}).status_code == 400
    assert login(c, email="new@example.test").status_code == 200
    assert c.get("/api/inventories").status_code == 403
    admin = TestClient(app)
    login(admin)
    enroll(admin)
    r = admin.post(
        "/api/auth/invitations", json={"email": "invitee@example.test", "role": "viewer"}
    )
    assert r.status_code == 201, r.text
    token = mail_token(database, settings)
    assert c.post("/api/auth/verification/complete", json={"token": token}).status_code == 400
    assert (
        c.post("/api/auth/activate", json={"token": token, "new_password": PASSWORD}).status_code
        == 200
    )
    assert login(c, email="invitee@example.test").status_code == 200
    assert c.get("/api/auth/me").json()["user"]["role"] == "viewer"
    assert c.get("/api/inventories").status_code == 403
    enroll(c)  # viewers can secure their own account without gaining write privileges
    assert c.get("/api/inventories").status_code == 200
    assert c.post("/api/demo").status_code == 403
    assert c.post("/api/auth/invitations", json={"email": "bad@example.test"}).status_code == 403


def test_shared_throttle_is_atomic_persistent_across_engines(setup: IdentitySetup) -> None:
    settings, _, database, _ = setup
    other = db__database.Database(settings.db_url)

    def take(i: int) -> bool:
        return throttle(database if i % 2 else other, "shared-independent-case", limit=5)

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(take, range(20)))
    assert sum(results) == 5
    restarted = db__database.Database(settings.db_url)
    assert not throttle(restarted, "shared-independent-case", limit=5)


def test_expired_action_and_missing_mail_fail_closed(setup: IdentitySetup) -> None:
    settings, _, database, c = setup
    c.post("/api/auth/recovery/request", json={"email": "admin@example.test"})
    token = mail_token(database, settings)
    with database.sessions() as s:
        row = s.scalar(select(db__models.ActionToken))
        assert row is not None
        row.expires_at = time.time() - 1
        s.commit()
    assert (
        c.post(
            "/api/auth/recovery/complete", json={"token": token, "new_password": PASSWORD}
        ).status_code
        == 400
    )
    settings.smtp_host = None
    assert (
        c.post("/api/auth/recovery/request", json={"email": "unknown@example.test"}).status_code
        == 503
    )


def test_mail_worker_tls_delivery_and_secret_erasure(
    setup: IdentitySetup, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings, _, database, c = setup
    c.post("/api/auth/recovery/request", json={"email": "admin@example.test"})
    seen = []

    class SMTP:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        def __enter__(self) -> SMTP:
            return self

        def __exit__(self, *args: object) -> None:
            pass

        def starttls(self, **kwargs: object) -> None:
            seen.append("tls")

        def send_message(self, message: EmailMessage) -> None:
            seen.append(message.get_content())

    monkeypatch.setattr("openscope.infrastructure.mail.smtp.smtplib.SMTP", SMTP)
    assert deliver_mail(database, settings) == {"sent": 1, "failed": 0}
    assert seen[0] == "tls" and "#action=reset&token=" in seen[1]
    assert deliver_mail(database, settings) == {"sent": 0, "failed": 0}
    with database.sessions() as s:
        mail = s.scalar(select(db__models.MailOutbox))
        assert mail is not None
        assert mail.ciphertext == ""


def test_password_change_session_revocation_and_deactivation(setup: IdentitySetup) -> None:
    _, app, database, c = setup
    login(c)
    _, codes = enroll(c)
    second = TestClient(app)
    assert login(second, code=codes[0]).status_code == 200
    r = c.post(
        "/api/auth/password",
        json={
            "current_password": PASSWORD,
            "new_password": "Changed secure password 456",
            "totp_code": codes[1],
        },
    )
    assert r.status_code == 200, r.text
    assert second.get("/api/inventories").status_code == 401
    with database.sessions() as s:
        user = s.scalar(select(db__models.User))
        assert user is not None
        assert password_matches("Changed secure password 456", user.password_hash)
        user.is_active = False
        s.commit()
    assert c.get("/api/inventories").status_code == 401


def test_same_recovery_code_cannot_create_two_sessions_concurrently(setup: IdentitySetup) -> None:
    _, app, _, c = setup
    login(c)
    _, codes = enroll(c)

    def attempt(_: int) -> int:
        return login(TestClient(app), code=codes[0]).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(attempt, range(2)))
    assert statuses.count(200) == 1
    assert all(status in (200, 401, 409) for status in statuses)
