"""Deterministic synthetic identity probes; never send mail or use customer secrets."""

from __future__ import annotations

import hashlib
import json
from typing import Any
from unittest.mock import patch

import pyotp
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select

from openscope.identity.application.models import IdentityFailure
from openscope.infrastructure.persistence.sqlalchemy import database as db__database
from openscope.infrastructure.persistence.sqlalchemy import (
    identity_actions as security__identity_actions,
)
from openscope.infrastructure.persistence.sqlalchemy import models as db__models
from openscope.infrastructure.security import identity_effects as security__identity_effects
from openscope.infrastructure.security import passwords as auth__passwords
from openscope.infrastructure.system.settings import Settings as Settings
from openscope.interfaces.api.error_mapping import identity_errors, supplier_errors
from openscope.interfaces.api.schemas import identity as auth__identity
from openscope.suppliers.application.models import SupplierFailure

SYNTHETIC_KEY = "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA="
SYNTHETIC_SECRET = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"
NOW = 1800.0


def settings(**overrides: Any) -> Settings:
    """Build local-only settings with a public, deliberately synthetic encryption key."""
    values: dict[str, Any] = {
        "security_key": SYNTHETIC_KEY,
        "public_url": "https://identity.example.test/base/",
        "smtp_host": "smtp.example.test",
        "mail_from": "identity@example.test",
        "datasets": [],
    }
    return Settings(**(values | overrides))


def outcome(error: Exception) -> dict[str, Any]:
    """Retain exact HTTP diagnostics or validation diagnostics without exception objects."""
    if isinstance(error, (IdentityFailure, SupplierFailure)):
        try:
            with identity_errors(), supplier_errors():
                raise error
        except HTTPException as mapped:
            return outcome(mapped)
    if isinstance(error, HTTPException):
        return {"error": "HTTPException", "status": error.status_code, "detail": error.detail}
    if isinstance(error, ValidationError):
        return {"error": "ValidationError", "details": json.loads(error.json(include_url=False))}
    return {"error": type(error).__name__, "message": str(error)}


def probe(case: dict[str, Any]) -> Any:
    """Exercise the original API boundary with deterministic clock, tokens and inputs."""
    kind = case["kind"]
    if kind == "email":
        try:
            return {"email": auth__identity.EmailIn(email=case["value"]).email}
        except ValueError as error:
            return outcome(error)
    if kind == "password":
        encoded = case["encoded"]
        return {"matches": auth__passwords.password_matches(case["password"], encoded)}
    if kind == "hash":
        return {"encoded": auth__passwords.password_hash(case["password"], case["salt"])}
    if kind == "digest":
        return {"digest": security__identity_effects.digest(case["value"])}
    if kind == "mail":
        try:
            security__identity_effects.mail_ready(settings(**case["settings"]))
            return {"ready": True}
        except (IdentityFailure, HTTPException, ValueError) as error:
            return outcome(error)
    if kind == "mfa":
        config = settings(**case.get("settings", {}))
        ciphertext = security__identity_effects.encrypt(settings(), SYNTHETIC_SECRET)
        user = db__models.User(
            id="synthetic-user",
            mfa_ciphertext=case.get("ciphertext", ciphertext),
            mfa_last_step=case["last_step"],
            recovery_hashes=[
                security__identity_effects.digest(f"recovery:synthetic-user:{value}")
                for value in case["recovery"]
            ],
        )
        with patch("time.time", return_value=NOW) as clock:
            try:
                result: Any = {
                    "accepted": security__identity_effects.second_factor(user, case["code"], config)
                }
            except (IdentityFailure, HTTPException, ValueError, TypeError) as error:
                result = outcome(error)
            return result | {
                "last_step": user.mfa_last_step,
                "hashes": user.recovery_hashes,
                "clock_calls": clock.call_count,
            }
    database = db__database.Database("sqlite://")
    try:
        if kind == "throttle":
            with database.sessions() as session:
                session.add(db__models.RateBucket(key="stale", count=2, expires_at=0))
                session.commit()
            with patch("time.time", return_value=case["now"]):
                accepted = [
                    security__identity_actions.throttle(
                        database, "synthetic-bucket", limit=case["limit"], window=case["window"]
                    )
                    for _ in range(case["attempts"])
                ]
            with database.sessions() as session:
                return {
                    "accepted": accepted,
                    "rows": [
                        {"key": row.key, "count": row.count, "expires_at": row.expires_at}
                        for row in session.scalars(
                            select(db__models.RateBucket).order_by(db__models.RateBucket.key)
                        )
                    ],
                }
        with database.sessions() as session:
            session.add(db__models.Workspace(id="synthetic-workspace", name="Synthetic"))
            session.flush()
            user = db__models.User(
                id="synthetic-user",
                tenant_id="synthetic-workspace",
                email="synthetic@example.test",
                password_hash="not-a-real-password",
                is_active=case.get("active", True),
            )
            session.add(user)
            session.commit()
            if kind == "action":
                session.add(
                    db__models.ActionToken(
                        token_hash=security__identity_effects.digest("synthetic-action-token"),
                        user_id=user.id,
                        purpose=case["stored_purpose"],
                        expires_at=case["expires_at"],
                        used_at=case["used_at"],
                    )
                )
                session.commit()
                with patch("time.time", return_value=NOW):
                    try:
                        row, found = security__identity_actions.action(
                            session, case["token"], case["purpose"]
                        )
                        return {"purpose": row.purpose, "user": found.id, "used_at": row.used_at}
                    except (HTTPException, IdentityFailure) as error:
                        return outcome(error)
            assert kind == "queue"
            session.add(
                db__models.ActionToken(
                    token_hash="previous",
                    user_id=user.id,
                    purpose=case["purpose"],
                    expires_at=0,
                    used_at=None,
                )
            )
            session.add(
                db__models.ActionToken(
                    token_hash="other-purpose",
                    user_id=user.id,
                    purpose="unrelated",
                    expires_at=0,
                    used_at=None,
                )
            )
            session.commit()
            with (
                patch("time.time", return_value=NOW),
                patch(
                    "secrets.token_urlsafe",
                    return_value="synthetic-action-token",
                ),
            ):
                try:
                    security__identity_actions.queue_action(
                        session, user, case["purpose"], settings()
                    )
                    queued: Any = {"queued": True}
                except (IdentityFailure, HTTPException, KeyError) as error:
                    queued = outcome(error)
                session.flush()
            return queued | {
                "actions": [
                    {
                        "hash": row.token_hash,
                        "purpose": row.purpose,
                        "expires_at": row.expires_at,
                        "used_at": row.used_at,
                    }
                    for row in session.scalars(
                        select(db__models.ActionToken).order_by(db__models.ActionToken.token_hash)
                    )
                ],
                "mail": [
                    {
                        "recipient": row.recipient,
                        "subject": row.subject,
                        "body": security__identity_effects.decrypt(settings(), row.ciphertext),
                        "expires_at": row.expires_at,
                        "claimed_until": row.claimed_until,
                        "attempts": row.attempts,
                        "delivered_at": row.delivered_at,
                    }
                    for row in session.scalars(select(db__models.MailOutbox))
                ],
            }
    finally:
        database.engine.dispose()


def baseline_cases() -> list[dict[str, Any]]:
    """Define independent edge probes before changing any security implementation."""
    cases: list[dict[str, Any]] = []
    for email in [
        " Name@Example.TEST ",
        "a@b.c",
        "a+b@example.test",
        "no-at",
        "a@localhost",
        "a @example.test",
        "a\t@example.test",
        "@example.test",
        "a@@b.c",
        "",
        "a" * 255,
        "É@Example.Test",
        "a@example.test\n",
    ]:
        cases.append({"kind": "email", "value": email})
    for value in ["", "synthetic-token", "日本語"]:
        cases.append({"kind": "digest", "value": value})
    for password, salt in [
        ("Synthetic password 123", "salt"),
        ("日本語のパスワード", "fixed-salt"),
    ]:
        cases.append({"kind": "hash", "password": password, "salt": salt})
    password = "Synthetic password 123"
    modern = auth__passwords.password_hash(password, "fixed")
    historical = (
        "scrypt$fixed$" + hashlib.scrypt(password.encode(), salt=b"fixed", n=16384, r=8, p=1).hex()
    )
    for encoded, supplied in [
        (modern, password),
        (modern, "wrong"),
        (historical, password),
        (historical, "wrong"),
        ("", password),
        ("bad$format", password),
        (modern.replace("600000", "1"), password),
        ("pbkdf2-sha256$600000$$bad", password),
        ("scrypt$x$bad", password),
    ]:
        cases.append({"kind": "password", "password": supplied, "encoded": encoded})
    for config in [
        {},
        {"security_key": None},
        {"security_key": "invalid"},
        {"security_key": None, "public_url": "http://bad", "smtp_host": None},
        {"public_url": None},
        {"public_url": "http://example.test"},
        {"public_url": "https:///missing"},
        {"public_url": "https://u:p@example.test"},
        {"public_url": "https://example.test/path?x=y#fragment"},
        {"public_url": "https://["},
        {"smtp_host": None},
        {"mail_from": None},
        {"smtp_host": ""},
        {"mail_from": ""},
    ]:
        cases.append({"kind": "mail", "settings": config})
    codes: list[str | None] = [
        None,
        "",
        "bad",
        " AB CD EF 12 34 56 ",
        "not-a-match",
        "１２３４５６",
    ]
    codes += [pyotp.TOTP(SYNTHETIC_SECRET).at((60 + offset) * 30) for offset in [-2, -1, 0, 1, 2]]
    for code in codes:
        for last_step in [58, 60, 61]:
            cases.append(
                {
                    "kind": "mfa",
                    "code": code,
                    "last_step": last_step,
                    "recovery": ["abcdef123456", "abcdef123456", "other"],
                }
            )
    mfa_overrides: list[dict[str, Any]] = [
        {"ciphertext": None},
        {"ciphertext": "bad"},
        {"settings": {"security_key": None}},
        {"settings": {"security_key": "bad"}},
    ]
    for extra in mfa_overrides:
        for code in [None, "123456", "abcdef123456"]:
            cases.append({"kind": "mfa", "code": code, "last_step": 59, "recovery": [], **extra})
    # A replayed numeric TOTP may still be a separately valid recovery code.
    numeric = pyotp.TOTP(SYNTHETIC_SECRET).at(60 * 30)
    cases.append({"kind": "mfa", "code": numeric, "last_step": 61, "recovery": [numeric]})
    for purpose in ["verify", "activate", "reset", "unknown"]:
        cases.append({"kind": "queue", "purpose": purpose})
    for expires in [NOW - 1, NOW, NOW + 1]:
        for used in [None, 0.0, NOW - 1]:
            cases.append(
                {
                    "kind": "action",
                    "token": "synthetic-action-token",
                    "purpose": "verify",
                    "stored_purpose": "verify",
                    "expires_at": expires,
                    "used_at": used,
                }
            )
    action_overrides: list[dict[str, Any]] = [
        {"purpose": "reset"},
        {"token": "unknown"},
        {"active": False},
    ]
    for extra in action_overrides:
        cases.append(
            {
                "kind": "action",
                "token": "synthetic-action-token",
                "purpose": "verify",
                "stored_purpose": "verify",
                "expires_at": NOW + 1,
                "used_at": None,
                **extra,
            }
        )
    for now in [1799.0, 1800.0, 1802.0]:
        for limit in [0, 2]:
            cases.append(
                {"kind": "throttle", "now": now, "limit": limit, "window": 600, "attempts": 3}
            )
    return [{"name": f"{case['kind']}-{index:03}", **case} for index, case in enumerate(cases)]
