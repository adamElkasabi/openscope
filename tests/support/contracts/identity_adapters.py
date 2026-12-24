"""Synthetic pre-9c crypto/SMTP/outbox probes; no real SMTP connection or customer data."""

from __future__ import annotations

import base64
import pickle
import smtplib
from contextlib import ExitStack
from email.message import EmailMessage
from tempfile import TemporaryDirectory
from typing import Any
from unittest.mock import patch

from cryptography.fernet import Fernet
from sqlalchemy import select

from openscope.infrastructure.persistence.sqlalchemy import database as db__database
from openscope.infrastructure.persistence.sqlalchemy import models as db__models
from openscope.infrastructure.persistence.sqlalchemy import sessions as db__sessions
from openscope.infrastructure.security import identity_effects as security__identity_effects
from openscope.infrastructure.security import passwords as auth__passwords
from openscope.infrastructure.workers import mail as security__mail
from tests.support.contracts.identity_contracts import outcome, settings

NOW = 1800000000.0


def fixed_encrypt(self: Fernet, data: bytes) -> bytes:
    """Use genuine Fernet encoding with only clock/IV fixed, including Rust versions."""
    return self._encrypt_from_parts(data, int(NOW), b"\x01" * 16)


def crypto_probe(case: dict[str, Any]) -> dict[str, Any]:
    """Retain exact Fernet format/UTF-8/errors with a fixed public test-only IV/clock."""
    with patch("time.time", return_value=NOW), patch.object(Fernet, "encrypt", fixed_encrypt):
        try:
            if case["operation"] == "encrypt":
                return {
                    "value": security__identity_effects.encrypt(
                        settings(**case["settings"]), case["value"]
                    )
                }
            if case["operation"] == "decrypt":
                return {
                    "value": security__identity_effects.decrypt(
                        settings(**case["settings"]), case["value"]
                    )
                }
            raise AssertionError(case)
        except Exception as error:
            return outcome(error)


def mail_probe(case: dict[str, Any]) -> dict[str, Any]:
    """Capture SMTP order, worker results, lease/body state and supplier audit effects."""
    trace: list[Any] = []
    with TemporaryDirectory(prefix="identity-mail-", dir="/var/tmp") as folder:
        config = settings(**({"db_url": f"sqlite:///{folder}/mail.db"} | case.get("settings", {})))
        database = db__database.Database(config.db_url)
        try:
            with (
                patch("time.time", return_value=NOW),
                patch.object(Fernet, "encrypt", fixed_encrypt),
                database.sessions() as session,
            ):
                session.add(db__models.Workspace(id="synthetic-workspace", name="Synthetic"))
                session.flush()
                db__sessions.bind_tenant(session, "synthetic-workspace")
                request = db__models.SupplierRequest(
                    tenant_id="synthetic-workspace",
                    supplier="Synthetic",
                    email="supplier@example.test",
                    reporting_year=2026,
                    token_hash="synthetic-token",
                    expires_at=NOW + 1000,
                )
                session.add(request)
                session.flush()
                for index, row in enumerate(case["rows"]):
                    ciphertext = security__identity_effects.encrypt(
                        settings(), f"Synthetic body {index}\n日本語"
                    )
                    session.add(
                        db__models.MailOutbox(
                            id=index + 1,
                            recipient=row.get("recipient", "recipient@example.test"),
                            subject="Synthetic subject",
                            ciphertext="broken" if row.get("broken") else ciphertext,
                            expires_at=row.get("expires", NOW + 1000),
                            claimed_until=row.get("claimed", 0),
                            attempts=row.get("attempts", 0),
                            delivered_at=row.get("delivered"),
                            supplier_tenant_id="synthetic-workspace"
                            if row.get("supplier")
                            else None,
                            supplier_request_id=request.id if row.get("supplier") else None,
                        )
                    )
                session.commit()
            original_decrypt = Fernet.decrypt

            def observed_decrypt(self: Fernet, token: bytes | str, ttl: int | None = None) -> bytes:
                trace.append("decrypt")
                return original_decrypt(self, token, ttl)

            count = 0

            class SMTP:
                def __init__(self, *args: Any, **kwargs: Any) -> None:
                    nonlocal count
                    count += 1
                    self.number = count
                    trace.append(["connect", list(args), kwargs])
                    self.fail("connect")

                def fail(self, stage: str) -> None:
                    if case.get("failure") == stage and self.number == case.get("fail_message", 1):
                        if case.get("os_error"):
                            raise OSError("synthetic transport failure")
                        raise smtplib.SMTPException("synthetic transport failure")

                def __enter__(self) -> SMTP:
                    trace.append("enter")
                    self.fail("enter")
                    return self

                def __exit__(self, *args: object) -> None:
                    trace.append("exit")
                    self.fail("exit")

                def starttls(self, **kwargs: Any) -> None:
                    assert kwargs == {"context": "synthetic-tls-context"}
                    trace.append("starttls")
                    self.fail("starttls")

                def login(self, username: str, password: str) -> None:
                    trace.append(["login", username, password])
                    self.fail("login")

                def send_message(self, message: EmailMessage) -> None:
                    trace.append(
                        [
                            "send",
                            str(message["From"]),
                            str(message["To"]),
                            str(message["Subject"]),
                            message.get_content(),
                            message.as_string(),
                        ]
                    )
                    self.fail("send")

            def tls_context() -> str:
                trace.append("tls-context")
                return "synthetic-tls-context"

            with ExitStack() as stack:
                stack.enter_context(patch("time.time", return_value=NOW))
                stack.enter_context(patch("smtplib.SMTP", SMTP))
                stack.enter_context(patch("ssl.create_default_context", tls_context))
                stack.enter_context(patch.object(Fernet, "decrypt", observed_decrypt))
                try:
                    result: dict[str, Any] = {
                        "result": security__mail.deliver_mail(
                            database, config, maximum=case.get("maximum", 50)
                        )
                    }
                except Exception as error:
                    result = outcome(error)
            with database.sessions() as session:
                db__sessions.bind_tenant(session, "synthetic-workspace")
                return result | {
                    "trace": trace,
                    "rows": [
                        {
                            "id": row.id,
                            "ciphertext": row.ciphertext,
                            "expires": row.expires_at,
                            "claimed": row.claimed_until,
                            "attempts": row.attempts,
                            "delivered": row.delivered_at,
                        }
                        for row in session.scalars(
                            select(db__models.MailOutbox).order_by(db__models.MailOutbox.id)
                        )
                    ],
                    "events": [
                        {
                            "tenant": event.tenant_id,
                            "request": event.request_id,
                            "kind": event.kind,
                            "actor": event.actor,
                            "data": event.data,
                        }
                        for event in session.scalars(
                            select(db__models.SupplierEvent).order_by(db__models.SupplierEvent.id)
                        )
                    ],
                }
        finally:
            database.engine.dispose()


def cases() -> dict[str, Any]:
    """Define before-edit cases covering formats, SMTP branches and outbox boundaries."""
    crypto: list[dict[str, Any]] = []
    for text in ["", "synthetic secret", "日本語\nbody", "line one\nline two"]:
        encrypted = crypto_probe({"operation": "encrypt", "settings": {}, "value": text})["value"]
        crypto += [
            {"operation": "encrypt", "settings": {}, "value": text},
            {"operation": "decrypt", "settings": {}, "value": encrypted},
        ]
    for config in [
        {"security_key": None},
        {"security_key": "bad"},
        {"security_key": base64.urlsafe_b64encode(b"1" * 32).decode()},
    ]:
        for operation in ["encrypt", "decrypt"]:
            crypto.append({"operation": operation, "settings": config, "value": encrypted})
    for text in ["", "broken", "日本語"]:
        crypto.append({"operation": "decrypt", "settings": {}, "value": text})
    mail: list[dict[str, Any]] = [
        {"name": "success", "rows": [{}]},
        {
            "name": "tls-auth",
            "settings": {"smtp_username": "synthetic-user", "smtp_password": "synthetic-password"},
            "rows": [{"supplier": True}],
        },
        {"name": "no-tls", "settings": {"smtp_starttls": False}, "rows": [{}]},
        {"name": "empty-password", "settings": {"smtp_username": "synthetic-user"}, "rows": [{}]},
        {"name": "bad-ciphertext", "rows": [{"broken": True, "supplier": True}]},
        {"name": "header-before-decrypt", "rows": [{"recipient": "bad\nheader", "broken": True}]},
        {"name": "maximum-one", "maximum": 1, "rows": [{}, {}]},
        {"name": "maximum-zero", "maximum": 0, "rows": [{}]},
        {"name": "maximum-negative", "maximum": -1, "rows": [{}, {}]},
        {"name": "expires-equal", "rows": [{"expires": NOW}]},
        {"name": "expired", "rows": [{"expires": NOW - 1}]},
        {"name": "claim-equal", "rows": [{"claimed": NOW}]},
        {"name": "claim-future", "rows": [{"claimed": NOW + 1}]},
        {"name": "last-attempt", "rows": [{"attempts": 4}]},
        {"name": "attempt-limit", "rows": [{"attempts": 5}]},
        {"name": "delivered-zero", "rows": [{"delivered": 0}]},
        {"name": "expired-delivered", "rows": [{"delivered": 1, "expires": NOW}]},
        {
            "name": "mixed-send-failure",
            "failure": "send",
            "rows": [{"supplier": True}, {"supplier": True}],
        },
        {
            "name": "last-failed-attempt",
            "failure": "send",
            "rows": [{"attempts": 4, "supplier": True}],
        },
    ]
    for stage in ["connect", "enter", "starttls", "login", "send", "exit"]:
        mail.append(
            {
                "name": "failure-" + stage,
                "failure": stage,
                "settings": {"smtp_username": "synthetic-user"},
                "rows": [{"supplier": True}],
            }
        )
    for config in [
        {"security_key": None},
        {"security_key": "bad"},
        {"smtp_host": None},
        {"public_url": "http://bad.test"},
    ]:
        mail.append({"name": "configuration-" + str(len(mail)), "settings": config, "rows": [{}]})
    mail.append({"name": "os-error", "failure": "send", "os_error": True, "rows": [{}]})
    return {
        "crypto": [{"name": f"crypto-{i}", **case} for i, case in enumerate(crypto)],
        "mail": mail,
        "pickles": {
            name: base64.b64encode(
                pickle.dumps(getattr(auth__passwords, name), protocol=4)
            ).decode()
            for name in ["password_hash", "password_matches"]
        },
    }
