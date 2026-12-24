"""Deterministic full identity workflow probes against real SQLite and HTTP boundaries."""

from __future__ import annotations

import hashlib
import re
from contextlib import ExitStack
from tempfile import TemporaryDirectory
from typing import Any
from unittest.mock import patch

import pyotp
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from openscope.composition.authentication import middleware_bindings
from openscope.composition.identity import context
from openscope.infrastructure.persistence.sqlalchemy import database as db__database
from openscope.infrastructure.persistence.sqlalchemy import models as db__models
from openscope.infrastructure.security import identity_effects as security__identity_effects
from openscope.infrastructure.security import passwords as auth__passwords
from openscope.interfaces.api.cookies import ResponseCookies
from openscope.interfaces.api.middleware import authentication as auth__authentication
from openscope.interfaces.api.routes.identity import router
from openscope.interfaces.cli import manage as manage__manage
from tests.support.contracts.identity_contracts import SYNTHETIC_SECRET, outcome, settings
from tests.support.framework.resources import release_application_test_resources

NOW = 1800000000.0
PASSWORD = "Synthetic password 123"
NEW_PASSWORD = "Changed synthetic password 456"


def synthetic_hash(password: str, salt: str | None = None) -> str:
    """Avoid expensive KDFs only in workflow probes; original crypto contracts stay real."""
    return "synthetic$" + hashlib.sha256(password.encode()).hexdigest()


def synthetic_matches(password: str, encoded: str) -> bool:
    return encoded in {synthetic_hash(password), "scrypt$synthetic$" + synthetic_hash(password)}


def probe(case: dict[str, Any]) -> dict[str, Any]:
    """Run a synthetic scenario with deterministic IDs/clock and normalized audit timestamps."""
    temporary = TemporaryDirectory(prefix="identity-workflow-", dir="/var/tmp")
    config = settings(
        **(
            {
                "db_url": f"sqlite:///{temporary.name}/identity.db",
                "registration_enabled": True,
                "require_mfa": False,
                "require_verified_email": False,
                "cookie_secure": False,
            }
            | case.get("settings", {})
        )
    )
    database = db__database.Database(config.db_url)
    app = FastAPI()
    app.add_middleware(
        auth__authentication.AuthMiddleware, settings=config, bindings=middleware_bindings(database)
    )
    app.include_router(
        router(
            context(
                database,
                config,
                hash_password=lambda v: auth__passwords.password_hash(v),
                match_password=lambda v, e: auth__passwords.password_matches(v, e),
                dummy_hash=auth__passwords.DUMMY_HASH,
            ),
            config,
            lambda r: ResponseCookies(r, config),
            lambda: "orm-only-sqlite",
        )
    )

    @app.get("/api/private")
    @app.post("/api/private")
    def private() -> dict[str, bool]:
        return {"private": True}

    counter = 0

    def token_hex(nbytes: int) -> str:
        nonlocal counter
        counter += 1
        return f"{counter:0{nbytes * 2}x}"

    def token_urlsafe(nbytes: int) -> str:
        nonlocal counter
        counter += 1
        return f"synthetic-token-{counter:032}"

    clients: dict[str, TestClient] = {}
    responses: list[dict[str, Any]] = []
    recovery: list[str] = []
    try:
        with ExitStack() as stack:
            stack.enter_context(patch("time.time", return_value=NOW))
            stack.enter_context(patch("secrets.token_hex", side_effect=token_hex))
            stack.enter_context(patch("secrets.token_urlsafe", side_effect=token_urlsafe))
            stack.enter_context(patch("pyotp.random_base32", return_value=SYNTHETIC_SECRET))
            stack.enter_context(patch.object(auth__passwords, "password_hash", synthetic_hash))
            stack.enter_context(
                patch.object(auth__passwords, "password_matches", synthetic_matches)
            )
            stack.enter_context(patch.object(manage__manage, "password_hash", synthetic_hash))
            with database.sessions() as session:
                for index, seed in enumerate(case.get("users", [{"email": "admin@example.test"}])):
                    tenant = seed.get("tenant", "workspace")
                    if not session.get(db__models.Workspace, tenant):
                        session.add(db__models.Workspace(id=tenant, name=tenant.title()))
                        session.flush()
                    session.add(
                        db__models.User(
                            id=f"seed-{index}",
                            tenant_id=tenant,
                            email=seed["email"],
                            password_hash=("scrypt$synthetic$" if seed.get("historical") else "")
                            + synthetic_hash(PASSWORD),
                            role=seed.get("role", "admin"),
                            email_verified=seed.get("verified", True),
                            is_active=seed.get("active", True),
                        )
                    )
                session.commit()
            for step in case["steps"]:
                if "configure" in step:
                    for key, value in step["configure"].items():
                        setattr(config, key, value)
                    continue
                if "expire_actions" in step:
                    with database.sessions() as session:
                        for action in session.scalars(select(db__models.ActionToken)):
                            action.expires_at = NOW - 1
                        session.commit()
                    continue
                if "operator" in step:
                    try:
                        responses.append(
                            {"operator": manage__manage.provision(database, **step["operator"])}
                        )
                    except Exception as error:
                        responses.append(outcome(error))
                    continue
                body = dict(step.get("body", {}))
                for key, value in body.items():
                    if value == "$totp":
                        body[key] = pyotp.TOTP(SYNTHETIC_SECRET).at(int(NOW))
                    elif isinstance(value, str) and value.startswith("$recovery:"):
                        body[key] = recovery[int(value.split(":")[1])]
                    elif isinstance(value, str) and value.startswith("$token:"):
                        purpose = value.split(":")[1]
                        with database.sessions() as session:
                            messages = list(
                                session.scalars(
                                    select(db__models.MailOutbox).order_by(
                                        db__models.MailOutbox.id.desc()
                                    )
                                )
                            )
                            message = next(
                                security__identity_effects.decrypt(config, row.ciphertext)
                                for row in messages
                                if f"action={purpose}&"
                                in security__identity_effects.decrypt(config, row.ciphertext)
                            )
                            match = re.search(r"token=([A-Za-z0-9_-]+)", message)
                            assert match is not None
                            body[key] = match.group(1)
                name = step.get("client", "main")
                if name not in clients:
                    clients[name] = TestClient(app)
                client = clients[name]
                path = step["path"]
                if "@" in path:
                    prefix, email = path.split("@", 1)
                    with database.sessions() as session:
                        member = session.scalar(
                            select(db__models.User).where(db__models.User.email == email)
                        )
                        assert member is not None
                        path = prefix + member.id + "/disable"
                response = client.request(
                    step.get("method", "POST"),
                    "/api/auth" + path if not path.startswith("/api/") else path,
                    json=body if "body" in step else None,
                    headers=step.get("headers", {}),
                )
                data: Any = response.json() if response.content else None
                if isinstance(data, dict) and "recovery_codes" in data:
                    recovery = data["recovery_codes"]
                if path == "/events" and isinstance(data, list):
                    data = [{**event, "occurred_at": "<timestamp>"} for event in data]
                responses.append(
                    {
                        "status": response.status_code,
                        "body": data,
                        "cookies": [
                            re.sub(r"expires=[^;]+", "expires=<timestamp>", value)
                            for value in response.headers.get_list("set-cookie")
                        ],
                        "cache": response.headers.get("cache-control"),
                        "retry": response.headers.get("retry-after"),
                    }
                )
            with database.sessions() as session:
                state = {
                    "users": [
                        {
                            "id": u.id,
                            "email": u.email,
                            "tenant": u.tenant_id,
                            "role": u.role,
                            "active": u.is_active,
                            "verified": u.email_verified,
                            "password": u.password_hash,
                            "mfa": bool(u.mfa_ciphertext),
                            "last_step": u.mfa_last_step,
                            "recovery": u.recovery_hashes,
                            "version": u.version,
                        }
                        for u in session.scalars(
                            select(db__models.User).order_by(db__models.User.id)
                        )
                    ],
                    "sessions": [
                        {
                            "hash": s.token_hash,
                            "user": s.user_id,
                            "expires": s.expires_at,
                            "mfa": s.mfa_authenticated,
                        }
                        for s in session.scalars(
                            select(db__models.LoginSession).order_by(
                                db__models.LoginSession.token_hash
                            )
                        )
                    ],
                    "actions": [
                        {
                            "hash": a.token_hash,
                            "user": a.user_id,
                            "purpose": a.purpose,
                            "expires": a.expires_at,
                            "used": a.used_at,
                            "version": a.version,
                        }
                        for a in session.scalars(
                            select(db__models.ActionToken).order_by(
                                db__models.ActionToken.token_hash
                            )
                        )
                    ],
                    "mail": [
                        {
                            "subject": m.subject,
                            "recipient": m.recipient,
                            "body": security__identity_effects.decrypt(config, m.ciphertext),
                            "expires": m.expires_at,
                        }
                        for m in session.scalars(
                            select(db__models.MailOutbox).order_by(db__models.MailOutbox.id)
                        )
                    ],
                    "enrollments": [
                        {
                            "user": e.user_id,
                            "expires": e.expires_at,
                            "secret": security__identity_effects.decrypt(config, e.ciphertext),
                        }
                        for e in session.scalars(
                            select(db__models.MFAEnrollment).order_by(
                                db__models.MFAEnrollment.user_id
                            )
                        )
                    ],
                    "events": [
                        {
                            "actor": e.actor_id,
                            "tenant": e.tenant_id,
                            "event": e.event,
                            "details": e.details,
                        }
                        for e in session.scalars(
                            select(db__models.SecurityEvent).order_by(db__models.SecurityEvent.id)
                        )
                    ],
                }
        return {"responses": responses, "state": state}
    finally:
        for client in clients.values():
            client.close()
        database.engine.dispose()
        temporary.cleanup()
        release_application_test_resources()


def scenarios() -> list[dict[str, Any]]:
    """Exercise every current identity endpoint and operator provisioning before extraction."""
    login = {"path": "/login", "body": {"email": "admin@example.test", "password": PASSWORD}}
    register = {
        "path": "/register",
        "body": {"email": "new@example.test", "password": PASSWORD, "workspace": "New"},
    }
    setup = {"path": "/mfa/setup", "body": {"current_password": PASSWORD}}
    confirm = {"path": "/mfa/confirm", "body": {"code": "$totp"}}
    cases: list[dict[str, Any]] = [
        {
            "name": "sessions",
            "steps": [
                login,
                {"path": "/sessions", "method": "GET"},
                login,
                {"path": "/me", "method": "GET"},
                {"path": "/sessions/revoke"},
                {"path": "/logout"},
            ],
        },
        {"name": "registration", "steps": [register, register, {"path": "/logout"}]},
        {
            "name": "registration-closed",
            "settings": {"registration_enabled": False},
            "steps": [register],
        },
        {
            "name": "identity-disabled",
            "settings": {"auth_enabled": False},
            "steps": [
                login,
                register,
                {"path": "/verification/request", "body": {"email": "admin@example.test"}},
            ],
        },
        {
            "name": "login-invalid",
            "users": [{"email": "admin@example.test", "active": False}],
            "steps": [login],
        },
        {"name": "login-missing", "users": [], "steps": [login]},
        {
            "name": "login-unverified",
            "users": [{"email": "admin@example.test", "verified": False}],
            "settings": {"require_verified_email": True},
            "steps": [login],
        },
        {
            "name": "scrypt-upgrade",
            "users": [{"email": "admin@example.test", "historical": True}],
            "steps": [login],
        },
        {
            "name": "verification",
            "settings": {"require_verified_email": True},
            "steps": [
                register,
                {"path": "/verification/request", "body": {"email": "new@example.test"}},
                {"path": "/verification/complete", "body": {"token": "$token:verify"}},
                {"path": "/verification/complete", "body": {"token": "$token:verify"}},
            ],
        },
        {
            "name": "recovery",
            "steps": [
                login,
                {"path": "/recovery/request", "body": {"email": "admin@example.test"}},
                {
                    "path": "/recovery/complete",
                    "body": {"token": "$token:reset", "new_password": NEW_PASSWORD},
                },
                {"path": "/api/private", "method": "GET"},
                {
                    "path": "/recovery/complete",
                    "body": {"token": "$token:reset", "new_password": NEW_PASSWORD},
                },
            ],
        },
        {
            "name": "expired-action",
            "steps": [
                {"path": "/recovery/request", "body": {"email": "admin@example.test"}},
                {"expire_actions": True},
                {
                    "path": "/recovery/complete",
                    "body": {"token": "$token:reset", "new_password": NEW_PASSWORD},
                },
            ],
        },
        {
            "name": "enumeration",
            "steps": [
                {"path": "/recovery/request", "body": {"email": "unknown@example.test"}},
                {"path": "/verification/request", "body": {"email": "unknown@example.test"}},
            ],
        },
        {
            "name": "members",
            "steps": [
                login,
                {
                    "path": "/members",
                    "body": {
                        "email": "viewer@example.test",
                        "password": PASSWORD,
                        "role": "viewer",
                    },
                },
                {
                    "path": "/members",
                    "body": {"email": "viewer@example.test", "password": PASSWORD},
                },
                {"path": "/members", "method": "GET"},
                {"path": "/members/@viewer@example.test"},
                {"path": "/members/@admin@example.test"},
                {"path": "/members/unknown/disable"},
                {"path": "/events", "method": "GET"},
            ],
        },
        {
            "name": "viewer",
            "users": [{"email": "admin@example.test", "role": "viewer"}],
            "steps": [
                login,
                {"path": "/members", "method": "GET"},
                {"path": "/api/private"},
                {"path": "/api/private", "method": "GET"},
            ],
        },
        {
            "name": "invitation",
            "settings": {"require_verified_email": True},
            "steps": [
                login,
                {
                    "path": "/invitations",
                    "body": {"email": "invited@example.test", "role": "member"},
                },
                {
                    "path": "/activate",
                    "body": {"token": "$token:activate", "new_password": PASSWORD},
                },
                {"path": "/invitations", "body": {"email": "invited@example.test"}},
            ],
        },
        {
            "name": "mfa",
            "settings": {"require_mfa": True},
            "steps": [
                login,
                {"path": "/api/private", "method": "GET"},
                setup,
                {"path": "/mfa/confirm", "body": {"code": "000000"}},
                confirm,
                {"path": "/api/private", "method": "GET"},
                login,
                {
                    "path": "/login",
                    "client": "other",
                    "body": {
                        "email": "admin@example.test",
                        "password": PASSWORD,
                        "totp_code": "$totp",
                    },
                },
                {
                    "path": "/login",
                    "client": "other",
                    "body": {
                        "email": "admin@example.test",
                        "password": PASSWORD,
                        "totp_code": "$recovery:0",
                    },
                },
                {
                    "path": "/mfa/disable",
                    "body": {"current_password": PASSWORD, "totp_code": "$recovery:1"},
                },
            ],
        },
        {"name": "mfa-setup-again", "steps": [login, setup, setup, confirm, setup]},
        {
            "name": "mfa-unavailable",
            "steps": [
                login,
                confirm,
                {"path": "/mfa/setup", "body": {"current_password": "wrong"}},
            ],
        },
        {
            "name": "password",
            "steps": [
                login,
                {**login, "client": "other"},
                {
                    "path": "/password",
                    "body": {"current_password": "wrong", "new_password": NEW_PASSWORD},
                },
                {
                    "path": "/password",
                    "body": {"current_password": PASSWORD, "new_password": NEW_PASSWORD},
                },
                {"path": "/api/private", "method": "GET", "client": "other"},
            ],
        },
        {
            "name": "operator",
            "users": [],
            "steps": [
                {
                    "operator": {
                        "email": " OP@EXAMPLE.TEST ",
                        "workspace": "Operator",
                        "password": PASSWORD,
                    }
                },
                {
                    "operator": {
                        "email": "op@example.test",
                        "workspace": "Operator",
                        "password": PASSWORD,
                    }
                },
                {"operator": {"email": "bad", "workspace": "", "password": "short"}},
                {
                    "operator": {
                        "email": "other@example.test",
                        "workspace": " ",
                        "password": PASSWORD,
                    }
                },
            ],
        },
        {
            "name": "configuration-live",
            "steps": [
                {"configure": {"registration_enabled": False}},
                register,
                {"configure": {"registration_enabled": True}},
                register,
            ],
        },
    ]
    failure_settings: list[dict[str, Any]] = [
        {"security_key": None},
        {"security_key": "bad"},
        {"smtp_host": None},
    ]
    for overrides in failure_settings:
        cases.append(
            {
                "name": "mail-failure-" + next(iter(overrides)) + str(len(cases)),
                "settings": {"require_verified_email": True, **overrides},
                "steps": [
                    register,
                    {"path": "/recovery/request", "body": {"email": "admin@example.test"}},
                ],
            }
        )
    return cases
