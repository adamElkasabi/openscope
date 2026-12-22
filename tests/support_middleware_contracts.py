"""Synthetic accepted-12a configuration and middleware boundary probes, before extraction."""

from __future__ import annotations

import asyncio
import hashlib
from contextlib import ExitStack
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import patch

from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import Request
from starlette.responses import Response

from openscope.composition import authentication as auth_composition
from openscope.infrastructure.files import evidence_effects as supplier_evidence__evidence_effects
from openscope.infrastructure.persistence.sqlalchemy import models as native_models
from openscope.infrastructure.system import settings as settings__settings
from openscope.interfaces.api.middleware import authentication as auth__authentication
from openscope.interfaces.api.middleware import evidence as supplier_evidence__evidence
from openscope.interfaces.api.middleware import protection as protection__protection


def normalized(value: Any) -> Any:
    """Retain complete event/message structure without storing multi-megabyte synthetic bodies."""
    if isinstance(value, bytes):
        return {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()}
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(k): normalized(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [normalized(v) for v in value]
    return value


def scope(case: dict[str, Any]) -> dict[str, Any]:
    """Construct the exact Starlette request scope used by each synthetic probe."""
    return {
        "type": case.get("type", "http"),
        "method": case.get("method", "GET"),
        "path": case.get("path", "/api/private"),
        "root_path": "",
        "query_string": b"",
        "scheme": "https",
        "server": ("synthetic.test", 443),
        "client": (case.get("client", "synthetic-client"), 1234)
        if case.get("client", True) is not None
        else None,
        "headers": [(k.encode(), v.encode()) for k, v in case.get("headers", {}).items()],
    }


async def terminal(s: Any, receive: Any, send: Any) -> None:
    """Unused ASGI terminal: dispatch probes provide an explicit downstream function."""


def response(value: Response) -> dict[str, Any]:
    return {"status": value.status_code, "headers": list(value.raw_headers), "body": value.body}


def settings_probe(case: dict[str, Any]) -> dict[str, Any]:
    """Isolate environment and filesystem answers; record original reads and failure precedence."""
    root = cast(Any, settings__settings.Settings.from_env).__func__.__globals__["_REPO_EXAMPLES"]
    reads: list[Any] = []

    def exists(path: Path, kind: str) -> bool:
        reads.append([kind, str(path)])
        return (
            bool(case.get("repo_exists", False))
            if kind == "dir"
            else bool(case.get("rules_exist", False))
        )

    with (
        patch.dict("os.environ", case.get("env", {}), clear=True),
        patch.object(Path, "is_dir", lambda p: exists(p, "dir")),
        patch.object(Path, "is_file", lambda p: exists(p, "file")),
    ):
        try:
            config = settings__settings.Settings.from_env()
            if case.get("repeat_defaults"):
                config.add_demo_defaults()
            out: dict[str, Any] = {"settings": asdict(config)}
        except Exception as error:
            out = {"error": type(error).__name__, "message": str(error)}
    out["reads"] = reads

    def replace(value: Any) -> Any:
        if isinstance(value, str):
            return value.replace(str(root), "<repo-examples>")
        if isinstance(value, dict):
            return {k: replace(v) for k, v in value.items()}
        if isinstance(value, list):
            return [replace(v) for v in value]
        return value

    return cast(dict[str, Any], replace(normalized(out)))


async def headers_probe(case: dict[str, Any]) -> dict[str, Any]:
    events: list[str] = []

    async def downstream(request: Request) -> Response:
        events.append("downstream")
        return Response(
            "synthetic",
            status_code=case.get("status", 202),
            headers=case.get("response_headers", {}),
        )

    middleware = protection__protection.SecurityHeadersMiddleware(
        terminal, frame_ancestors=case.get("frame")
    )
    result = await middleware.dispatch(Request(scope(case)), downstream)
    return {"response": response(result), "events": events}


async def rate_probe(case: dict[str, Any]) -> dict[str, Any]:
    events: list[Any] = []
    now = 0.0

    def clock() -> float:
        events.append(["clock", now])
        return now

    async def downstream(request: Request) -> Response:
        events.append(["downstream", request.method, request.url.path])
        return Response("synthetic", status_code=case.get("downstream_status", 201))

    middleware = protection__protection.WriteRateLimitMiddleware(
        terminal, limit=case.get("limit", 2), window=case.get("window", 60.0), clock=clock
    )
    if case.get("cleanup"):
        for i in range(10001):
            middleware.hits[str(i)].append(-1000 if i % 2 else 0)
    results = []
    for item in case["requests"]:
        now = item.get("now", 0.0)
        try:
            result = await middleware.dispatch(Request(scope(item)), downstream)
            results.append(response(result))
        except Exception as error:
            results.append({"error": type(error).__name__, "message": str(error)})
    hits = {k: list(v) for k, v in middleware.hits.items()}
    encoded = repr(hits).encode()
    return {
        "responses": results,
        "events": events,
        "hits": hits
        if not case.get("cleanup")
        else {"count": len(hits), "sha256": hashlib.sha256(encoded).hexdigest()},
    }


async def body_probe(case: dict[str, Any]) -> dict[str, Any]:
    events: list[Any] = []
    messages = []
    for item in case.get("messages", []):
        messages.append(
            {
                "type": item.get("type", "http.request"),
                "body": b"s" * item.get("length", 0),
                "more_body": item.get("more", False),
            }
        )

    async def receive() -> Any:
        message = messages.pop(0) if messages else {"type": "http.disconnect"}
        events.append(["receive", message])
        return message

    async def send(message: Any) -> None:
        events.append(["send", message])

    async def downstream(s: Any, rx: Any, tx: Any) -> None:
        events.append(["downstream", s["type"], s["path"]])
        for _ in range(case.get("downstream_reads", 2)):
            events.append(["downstream-read", await rx()])
        await tx({"type": "http.response.start", "status": 202, "headers": []})
        await tx({"type": "http.response.body", "body": b"accepted"})

    with patch.object(supplier_evidence__evidence_effects, "FILE_LIMIT", case.get("file_limit", 8)):
        await supplier_evidence__evidence.EvidenceBodyLimit(
            downstream, file_limit=lambda: supplier_evidence__evidence_effects.FILE_LIMIT
        )(scope(case), receive, send)
    return {"events": events, "remaining_messages": len(messages)}


async def auth_probe(case: dict[str, Any]) -> dict[str, Any]:
    events: list[Any] = []
    config = settings__settings.Settings(**case.get("settings", {}))
    user = SimpleNamespace(
        id="synthetic-user",
        tenant_id="synthetic-tenant",
        role=case.get("role", "member"),
        email_verified=case.get("verified", True),
        is_active=case.get("active", True),
    )
    login = SimpleNamespace(
        expires_at=case.get("expiry", 1001.0),
        user_id=user.id,
        mfa_authenticated=case.get("mfa", True),
    )

    class Session:
        def __enter__(self) -> Session:
            events.append("session-enter")
            return self

        def __exit__(self, *args: Any) -> None:
            events.append("session-exit")

        def get(self, model: Any, key: str) -> Any:
            events.append(["get", model.__name__, key])
            if case.get("load_error"):
                raise SQLAlchemyError("synthetic load failure")
            return (
                (None if case.get("missing_login") else login)
                if model is native_models.LoginSession
                else (None if case.get("missing_user") else user)
            )

    def sessions() -> Session:
        events.append("sessions")
        return Session()

    def throttle(database: Any, key: str, *, limit: int) -> bool:
        events.append(["throttle", key, limit])
        if case.get("throttle_error"):
            raise (SQLAlchemyError if case["throttle_error"] == "sql" else ValueError)(
                "synthetic throttle failure"
            )
        return bool(case.get("allowed", True))

    def digest(token: str) -> str:
        events.append(["digest", token])
        return "synthetic-digest"

    def clock() -> float:
        events.append("clock")
        return 1000.0

    def identity(u: Any, s: Any) -> dict[str, Any]:
        events.append("identity")
        return {"role": u.role, "mfa_enrolled": case.get("enrolled", False), "id": u.id}

    async def downstream(request: Request) -> Response:
        events.append("downstream")
        return Response("synthetic", headers={"Cache-Control": "original"})

    request = Request(scope(case))
    request.state.tenant_id, request.state.user, request.state.mfa_authenticated = (
        "stale",
        {"stale": True},
        True,
    )
    with ExitStack() as stack:
        stack.enter_context(patch.object(vars(auth_composition)["actions"], "throttle", throttle))
        stack.enter_context(patch.object(auth_composition, "digest", digest))
        stack.enter_context(patch.object(vars(auth_composition)["time"], "time", clock))
        stack.enter_context(patch.object(auth_composition, "identity", identity))
        middleware = auth__authentication.AuthMiddleware(
            terminal,
            config,
            auth_composition.middleware_bindings(cast(Any, SimpleNamespace(sessions=sessions))),
        )
        result: dict[str, Any]
        try:
            result = {"response": response(await middleware.dispatch(request, downstream))}
        except Exception as error:
            result = {"error": type(error).__name__, "message": str(error)}
    return result | {"events": events, "state": request.scope["state"]}


def probe(case: dict[str, Any]) -> dict[str, Any]:
    """Execute the named unchanged boundary using explicit synthetic I/O collaborators."""
    kind = case["kind"]
    if kind == "settings":
        return settings_probe(case)
    if kind == "stack":
        return stack_probe(case)
    func = {"headers": headers_probe, "rate": rate_probe, "body": body_probe, "auth": auth_probe}[
        kind
    ]
    return cast(dict[str, Any], normalized(asyncio.run(func(case))))


def cases() -> list[dict[str, Any]]:
    """Explicit historical boundary inventory, not expectations derived from migrated code."""
    result: list[dict[str, Any]] = []

    def add(kind: str, name: str, **data: Any) -> None:
        result.append({"kind": kind, "name": name} | data)

    for name, data in cast(
        dict[str, dict[str, Any]],
        {
            "defaults": {},
            "repo-examples": {"repo_exists": True, "rules_exist": True, "repeat_defaults": True},
            "explicit-missing-demo": {"env": {"OPENSCOPE_DEMO_DIR": "/synthetic-demo"}},
            "shared-rejected": {
                "env": {"OPENSCOPE_AUTH_ENABLED": "0", "OPENSCOPE_SMTP_PORT": "broken"}
            },
            "shared-allowed": {
                "env": {"OPENSCOPE_AUTH_ENABLED": "0", "OPENSCOPE_ALLOW_SHARED_MODE": "1"}
            },
            "demo-implies-no-auth": {"env": {"OPENSCOPE_PUBLIC_DEMO": "1"}},
            "explicit-demo-auth": {
                "env": {"OPENSCOPE_PUBLIC_DEMO": "1", "OPENSCOPE_AUTH_ENABLED": "1"}
            },
            "empty-collections": {
                "env": {
                    "OPENSCOPE_DATASETS": " , , ",
                    "OPENSCOPE_STATIC_DIR": "",
                    "OPENSCOPE_DEMO_DIR": "",
                }
            },
            "custom-paths": {
                "env": {
                    "OPENSCOPE_DATASETS": " alpha, beta ,,alpha ",
                    "OPENSCOPE_FACTOR_FILES": "one.csv, two.csv,,",
                    "OPENSCOPE_RULE_FILES": " /synthetic-demo/classification_rules_example.csv ",
                    "OPENSCOPE_DEMO_DIR": "/synthetic-demo",
                    "OPENSCOPE_STATIC_DIR": "relative/static",
                    "OPENSCOPE_CORS_ORIGINS": " https://a.test,https://b.test,,",
                },
                "rules_exist": True,
            },
            "all-scalars": {
                "env": {
                    "OPENSCOPE_FRAME_ANCESTORS": "'self'",
                    "OPENSCOPE_SECURITY_KEY": "synthetic-key",
                    "OPENSCOPE_PUBLIC_URL": "https://synthetic.test",
                    "OPENSCOPE_SMTP_HOST": "smtp.test",
                    "OPENSCOPE_SMTP_PORT": "2525",
                    "OPENSCOPE_SMTP_USERNAME": "synthetic",
                    "OPENSCOPE_SMTP_PASSWORD": "synthetic-not-a-secret",
                    "OPENSCOPE_MAIL_FROM": "synthetic@example.test",
                    "OPENSCOPE_EVIDENCE_SCANNER": "synthetic-scanner",
                    "OPENSCOPE_DB_URL": "sqlite:///synthetic.db",
                    "OPENSCOPE_LLM_MODEL": "synthetic-model",
                    "OPENSCOPE_DEMO_WRITE_LIMIT": "-2",
                }
            },
        },
    ).items():
        add("settings", name, **data)
    for key in [
        "OPENSCOPE_AUTH_ENABLED",
        "OPENSCOPE_REQUIRE_MFA",
        "OPENSCOPE_REQUIRE_VERIFIED_EMAIL",
        "OPENSCOPE_SMTP_STARTTLS",
        "OPENSCOPE_DB_AUTO_MIGRATE",
        "OPENSCOPE_COOKIE_SECURE",
        "OPENSCOPE_REGISTRATION_ENABLED",
        "OPENSCOPE_LLM",
        "OPENSCOPE_PUBLIC_DEMO",
    ]:
        for value in ["1", "0", "true", "", " 1"]:
            add(
                "settings",
                key + "-" + repr(value),
                env={key: value, "OPENSCOPE_ALLOW_SHARED_MODE": "1"},
            )
    for key in ["OPENSCOPE_SMTP_PORT", "OPENSCOPE_DEMO_WRITE_LIMIT"]:
        for value in ["", "broken", "1.5", "0", "-1", " 12 "]:
            add("settings", key + "-" + repr(value), env={key: value})
    for path in ["/docs", "/docs/oauth2-redirect", "/docs/", "/api/private", "/api/openapi.json"]:
        for frame in [None, "'self' https://synthetic.test", ""]:
            add("headers", path + "-" + repr(frame), path=path, frame=frame)
    add(
        "headers",
        "preserve-existing",
        response_headers={
            "Content-Security-Policy": "existing",
            "X-Frame-Options": "SAMEORIGIN",
            "X-Content-Type-Options": "existing",
            "Referrer-Policy": "existing",
            "Permissions-Policy": "existing",
        },
        status=500,
    )
    for limit, window in [(2, 60.0), (0, 60.0), (-1, 60.0), (2, 0.0), (2, -1.0)]:
        add(
            "rate",
            f"window-{limit}-{window}",
            limit=limit,
            window=window,
            requests=[{"method": "POST", "now": n} for n in [0, 0, 0, 0.1, 59.1, 60, 61]],
        )
    add(
        "rate",
        "bypass-and-client-key",
        requests=[
            {
                "method": method,
                "path": path,
                "client": client,
                "headers": {"x-forwarded-for": "spoofed"},
            }
            for method, path, client in [
                ("GET", "/api/x", "a"),
                ("POST", "/api", "a"),
                ("POST", "/other", "a"),
                ("PUT", "/api/x", "a"),
                ("PATCH", "/api/x", "b"),
                ("DELETE", "/api/x", None),
                ("OPTIONS", "/api/x", "a"),
                ("POST", "/api/x", "a"),
                ("POST", "/api/x", "a"),
            ]
        ],
    )
    add("rate", "cleanup", cleanup=True, requests=[{"method": "POST", "now": 30}])
    add(
        "rate",
        "downstream-error-still-counts",
        downstream_status=500,
        requests=[{"method": "POST"}] * 3,
    )
    for name, data in cast(
        dict[str, dict[str, Any]],
        {
            "empty": {},
            "chunks": {"messages": [{"length": 3, "more": True}, {"length": 4}]},
            "exact-limit": {"messages": [{"length": 65544}]},
            "above-limit": {"messages": [{"length": 65545}]},
            "oversized-multi": {
                "messages": [{"length": 32772, "more": True}, {"length": 32773}, {"length": 1}]
            },
            "disconnect": {"messages": [{"type": "http.disconnect"}]},
            "partial-disconnect": {
                "messages": [{"length": 1, "more": True}, {"type": "http.disconnect"}]
            },
            "ignore-declared-length": {
                "headers": {"content-length": "999999999"},
                "messages": [{"length": 2}],
            },
            "real-default-boundary": {
                "file_limit": 5 * 1024 * 1024,
                "messages": [{"length": 5 * 1024 * 1024 + 65536}],
            },
        },
    ).items():
        add("body", name, method="POST", path="/api/supplier-portal/evidence", **data)
    for data in [
        {"type": "websocket"},
        {"method": "GET"},
        {"path": "/api/supplier-portal/evidence/"},
    ]:
        add(
            "body",
            "bypass-" + str(data),
            **({"method": "POST", "path": "/api/supplier-portal/evidence"} | data),
            messages=[{"length": 2}],
        )
    base: dict[str, Any] = {"headers": {"cookie": "openscope_session=synthetic-token"}}
    for name, data in cast(
        dict[str, dict[str, Any]],
        {
            "valid": {},
            "missing-login": {"missing_login": True},
            "missing-user": {"missing_user": True},
            "expired": {"expiry": 999},
            "expiry-equals-now": {"expiry": 1000},
            "inactive": {"active": False},
            "unverified": {"verified": False},
            "allow-unverified": {"verified": False, "settings": {"require_verified_email": False}},
            "mfa-required": {"mfa": False},
            "mfa-opt-out": {"mfa": False, "settings": {"require_mfa": False}},
            "enrolled-still-needs-mfa": {
                "mfa": False,
                "enrolled": True,
                "settings": {"require_mfa": False},
            },
            "viewer-write": {"role": "viewer", "method": "POST"},
            "viewer-read": {"role": "viewer"},
            "no-token": {"headers": {}},
            "empty-token": {"headers": {"cookie": "openscope_session="}},
            "long-token": {"headers": {"cookie": "openscope_session=" + "s" * 129}},
            "boundary-token": {"headers": {"cookie": "openscope_session=" + "s" * 128}},
            "load-error-not-swallowed": {"load_error": True},
            "auth-disabled": {"settings": {"auth_enabled": False}},
            "non-api": {"path": "/api"},
            "non-api-docs": {"path": "/docs"},
            "cross-origin": {"method": "POST", "headers": {"origin": "https://bad.test"}},
            "same-origin": {"method": "POST", "headers": {"origin": "https://synthetic.test"}},
            "allowed-cors": {
                "method": "POST",
                "headers": {"origin": "https://cors.test"},
                "settings": {"cors_origins": ["https://cors.test"]},
            },
            "cross-site-overrides-origin": {
                "method": "POST",
                "headers": {"origin": "https://synthetic.test", "sec-fetch-site": "cross-site"},
            },
            "auth-throttled": {"method": "POST", "path": "/api/auth/login", "allowed": False},
            "auth-throttle-sql": {
                "method": "POST",
                "path": "/api/auth/login",
                "throttle_error": "sql",
            },
            "auth-throttle-nonsql": {
                "method": "POST",
                "path": "/api/auth/login",
                "throttle_error": "other",
            },
            "auth-throttle-unknown-ip": {
                "method": "POST",
                "path": "/api/auth/login",
                "client": None,
            },
            "public-supplier": {"path": "/api/supplier-portal/request", "headers": {}},
        },
    ).items():
        add("auth", name, **(base | data))
    for path in sorted(auth__authentication.PUBLIC):
        add("auth", "public-" + path, path=path)
    for path in sorted(auth__authentication.SELF_SERVICE):
        add(
            "auth",
            "self-service-" + path,
            **base,
            path=path,
            method="POST",
            role="viewer",
            mfa=False,
        )
    add(
        "body",
        "zero-byte-request",
        method="POST",
        path="/api/supplier-portal/evidence",
        messages=[{"length": 0}],
    )
    for name, values in [
        ("shared", {"auth_enabled": False}),
        ("authenticated", {"auth_enabled": True}),
        ("public-demo", {"auth_enabled": False, "public_demo": True, "demo_write_limit": 1}),
        (
            "public-demo-cors",
            {
                "auth_enabled": False,
                "public_demo": True,
                "demo_write_limit": 1,
                "cors_origins": ["https://cors.test"],
            },
        ),
    ]:
        add("stack", name, settings=values)
    return result


def stack_probe(case: dict[str, Any]) -> dict[str, Any]:
    """Real assembled stack order and request/early-return headers from accepted create_app."""
    from fastapi.testclient import TestClient
    from support_resources import release_application_test_resources

    from openscope.bootstrap import create_app as create_app

    config = settings__settings.Settings(
        **(
            {"db_url": "sqlite://", "demo_dir": Path(__file__).resolve().parents[1] / "examples"}
            | case["settings"]
        )
    )
    app = create_app(config)
    for middleware in app.user_middleware:
        if cast(type[Any], middleware.cls).__name__ == "WriteRateLimitMiddleware":
            middleware.kwargs["clock"] = lambda: 1000.0
    results = []
    try:
        with TestClient(app) as client:
            for method, url, headers in [
                ("GET", "/api/health", {}),
                ("GET", "/api/private", {}),
                ("GET", "/docs", {}),
                (
                    "OPTIONS",
                    "/api/private",
                    {"origin": "https://cors.test", "access-control-request-method": "POST"},
                ),
                ("POST", "/api/missing", {}),
                ("POST", "/api/missing", {}),
            ]:
                response_value = client.request(
                    method, url, headers={"accept-encoding": "identity"} | headers
                )
                results.append(
                    {
                        "status": response_value.status_code,
                        "headers": list(response_value.headers.multi_items()),
                        "body": response_value.content,
                    }
                )
        return cast(
            dict[str, Any],
            normalized(
                {
                    "order": [cast(type[Any], m.cls).__name__ for m in app.user_middleware],
                    "responses": results,
                }
            ),
        )
    finally:
        app.state.database.engine.dispose()
        release_application_test_resources()
