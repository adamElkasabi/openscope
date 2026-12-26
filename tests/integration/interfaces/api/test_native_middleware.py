"""Native middleware behavior without legacy composition, ORM or configuration imports."""

import asyncio
from typing import Any

import pytest
from starlette.requests import Request
from starlette.responses import Response

from openscope.interfaces.api.middleware.authentication import (
    AuthenticationBindings,
    AuthMiddleware,
)
from openscope.interfaces.api.middleware.evidence import EvidenceBodyLimit
from openscope.interfaces.api.middleware.head import HeadToGetMiddleware
from openscope.interfaces.api.middleware.protection import (
    SecurityHeadersMiddleware,
    WriteRateLimitMiddleware,
)


async def terminal(scope: Any, receive: Any, send: Any) -> None:
    pass


def request(method: str = "GET", path: str = "/api/private") -> Request:
    return Request(
        {
            "type": "http",
            "method": method,
            "path": path,
            "root_path": "",
            "scheme": "https",
            "server": ("native.test", 443),
            "client": ("native", 1),
            "query_string": b"",
            "headers": [],
        }
    )


class Settings:
    auth_enabled = True
    cors_origins: list[str] = []
    require_mfa = False
    require_verified_email = True


@pytest.mark.parametrize("path", ["/api/private", "/api/auth/me", "/api/supplier-portal/request"])
def test_native_authentication_resets_state_and_reads_explicit_binding(path: str) -> None:
    calls = []

    def load(token: str, verified: Any, state: Any) -> None:
        calls.append([token, verified(), state.tenant_id, state.user, state.mfa_authenticated])
        state.user = {"role": "member", "mfa_enrolled": False}
        state.tenant_id = "native-tenant"

    async def downstream(req: Request) -> Response:
        assert req.state.tenant_id == "native-tenant"
        return Response("accepted")

    value = request(path=path)
    value.scope["headers"] = [(b"cookie", b"openscope_session=native-token")]
    result = asyncio.run(
        AuthMiddleware(
            terminal, Settings(), AuthenticationBindings(lambda key: True, load, (RuntimeError,))
        ).dispatch(value, downstream)
    )
    assert result.status_code == 200 and result.headers["cache-control"] == "no-store"
    assert calls == [["native-token", True, "legacy", None, False]]


def test_live_settings_are_not_copied_at_construction() -> None:
    config = Settings()
    middleware = AuthMiddleware(
        terminal,
        config,
        AuthenticationBindings(lambda key: True, lambda *args: None, (RuntimeError,)),
    )
    config.auth_enabled = False

    async def downstream(req: Request) -> Response:
        return Response("bypass")

    result = asyncio.run(middleware.dispatch(request(), downstream))
    assert "cache-control" not in result.headers


def test_only_injected_throttle_error_category_is_mapped() -> None:
    def throttle(key: str) -> bool:
        raise RuntimeError("native unavailable")

    async def downstream(req: Request) -> Response:
        raise AssertionError("must not call downstream")

    middleware = AuthMiddleware(
        terminal, Settings(), AuthenticationBindings(throttle, lambda *args: None, (RuntimeError,))
    )
    result = asyncio.run(middleware.dispatch(request("POST", "/api/auth/login"), downstream))
    assert result.status_code == 503


def test_security_headers_leave_preexisting_values_alone() -> None:
    async def downstream(req: Request) -> Response:
        return Response(
            headers={"Content-Security-Policy": "native-policy", "X-Frame-Options": "SAMEORIGIN"}
        )

    result = asyncio.run(
        SecurityHeadersMiddleware(terminal, frame_ancestors="'self'").dispatch(
            request(), downstream
        )
    )
    assert result.headers["content-security-policy"] == "native-policy"
    assert result.headers["x-frame-options"] == "SAMEORIGIN"


def test_rate_count_survives_downstream_exception_and_keeps_per_instance_state() -> None:
    async def downstream(req: Request) -> Response:
        raise RuntimeError("native downstream")

    one = WriteRateLimitMiddleware(terminal, limit=1, clock=lambda: 0.0)
    two = WriteRateLimitMiddleware(terminal, limit=1, clock=lambda: 0.0)
    with pytest.raises(RuntimeError):
        asyncio.run(one.dispatch(request("POST"), downstream))
    result = asyncio.run(one.dispatch(request("POST"), downstream))
    assert result.status_code == 429
    assert two.hits == {}


def test_evidence_limit_provider_is_lazy_and_live_for_each_consumed_chunk() -> None:
    events = []
    limits = iter([100, -65536])
    messages = iter(
        [
            {"type": "http.request", "body": b"s", "more_body": True},
            {"type": "http.request", "body": b"s", "more_body": False},
        ]
    )

    def limit() -> int:
        events.append("limit")
        return next(limits)

    async def receive() -> Any:
        events.append("receive")
        return next(messages)

    async def send(message: Any) -> None:
        events.append(message["type"])

    middleware = EvidenceBodyLimit(terminal, limit)
    assert events == []
    asyncio.run(middleware(request("POST", "/api/supplier-portal/evidence").scope, receive, send))
    assert events == [
        "receive",
        "limit",
        "receive",
        "limit",
        "http.response.start",
        "http.response.body",
    ]


def head_scope(method: str = "HEAD", path: str = "/api/health") -> dict[str, Any]:
    return {
        "type": "http",
        "method": method,
        "path": path,
        "root_path": "",
        "scheme": "https",
        "server": ("native.test", 443),
        "client": ("native", 1),
        "query_string": b"",
        "headers": [],
    }


@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_head_is_dispatched_as_get_and_keeps_start_headers_without_a_body(
    method: str,
) -> None:
    seen = []
    messages = []

    async def app(scope: Any, receive: Any, send: Any) -> None:
        seen.append(scope["method"])
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"content-length", b"7"), (b"content-type", b"text/plain")],
            }
        )
        await send({"type": "http.response.body", "body": b"chunk-", "more_body": True})
        await send({"type": "http.response.body", "body": b"end"})

    async def receive() -> Any:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Any) -> None:
        messages.append(message)

    asyncio.run(HeadToGetMiddleware(app)(head_scope(method), receive, send))
    assert seen == ["GET"]
    start = messages[0]
    assert start["status"] == 200
    assert (b"content-length", b"7") in start["headers"]
    bodies = [m for m in messages if m["type"] == "http.response.body"]
    if method == "HEAD":
        assert bodies == [{"type": "http.response.body", "body": b"", "more_body": False}]
    else:  # GET keeps the original streaming chunks unchanged
        assert [b["body"] for b in bodies] == [b"chunk-", b"end"]


def test_head_middleware_leaves_other_methods_and_non_http_scopes_untouched() -> None:
    seen = []

    async def app(scope: Any, receive: Any, send: Any) -> None:
        seen.append(scope["type"] + ":" + str(scope.get("method", "")))

    async def receive() -> Any:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Any) -> None:
        raise AssertionError(message)

    middleware = HeadToGetMiddleware(app)
    asyncio.run(middleware(head_scope("POST", "/api/demo"), receive, send))
    asyncio.run(middleware({"type": "websocket"}, receive, send))
    assert seen == ["http:POST", "websocket:"]
