"""Authentication HTTP decisions over explicit throttle and session-lookup bindings."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp


class AuthenticationSettings(Protocol):
    """Only the live configuration consumed by HTTP authentication decisions."""

    auth_enabled: bool
    cors_origins: list[str]
    require_verified_email: bool
    require_mfa: bool


class IdentityState(Protocol):
    """Request identity fields written at their original session-scope sequence points."""

    tenant_id: str
    user: dict[str, Any] | None
    mfa_authenticated: bool


@dataclass(frozen=True)
class AuthenticationBindings:
    """Explicit effects; only throttle availability errors receive HTTP503 mapping."""

    throttle: Callable[[str], bool]
    load_session: Callable[[str, Callable[[], bool], IdentityState], None]
    unavailable_errors: tuple[type[Exception], ...]


COOKIE = "openscope_session"
PUBLIC = {
    "/api/health",
    "/api/meta",
    "/api/auth/login",
    "/api/auth/register",
    "/api/auth/me",
    "/api/auth/logout",
    "/api/openapi.json",
    "/api/auth/recovery/request",
    "/api/auth/recovery/complete",
    "/api/auth/verification/request",
    "/api/auth/verification/complete",
    "/api/auth/activate",
}
SELF_SERVICE = {
    "/api/auth/mfa/setup",
    "/api/auth/mfa/confirm",
    "/api/auth/mfa/disable",
    "/api/auth/password",
    "/api/auth/sessions",
    "/api/auth/sessions/revoke",
}


class AuthMiddleware(BaseHTTPMiddleware):
    """Preserve authentication, origin, role and MFA gates without owning SQL or crypto."""

    def __init__(
        self, app: ASGIApp, settings: AuthenticationSettings, bindings: AuthenticationBindings
    ) -> None:
        """Retain live configuration and explicit effects, not eagerly read field values."""
        super().__init__(app)
        self.settings, self.bindings = settings, bindings

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Keep original short circuits, effect order and cache-header early-return behavior."""
        path = request.url.path
        request.state.tenant_id, request.state.user = "legacy", None
        request.state.mfa_authenticated = False
        if not self.settings.auth_enabled or not path.startswith("/api/"):
            return await call_next(request)
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            allowed = set(self.settings.cors_origins) | {str(request.base_url).rstrip("/")}
            if (origin and origin not in allowed) or request.headers.get(
                "sec-fetch-site"
            ) == "cross-site":
                return JSONResponse({"detail": "Cross-origin write rejected"}, status_code=403)
        if path.startswith("/api/auth/") and request.method == "POST":
            ip = request.client.host if request.client else "unknown"
            try:
                allowed_request = self.bindings.throttle(f"identity-ip:{ip}")
            except self.bindings.unavailable_errors:
                return JSONResponse({"detail": "Identity service unavailable"}, status_code=503)
            if not allowed_request:
                return JSONResponse(
                    {"detail": "Too many authentication attempts"},
                    status_code=429,
                    headers={"Retry-After": "600"},
                )
        token = request.cookies.get(COOKIE)
        if token and len(token) <= 128:
            self.bindings.load_session(
                token, lambda: self.settings.require_verified_email, request.state
            )
        public = path in PUBLIC or path.startswith("/api/supplier-portal/")
        if not public:
            if request.state.user is None:
                return JSONResponse({"detail": "Authentication required"}, status_code=401)
            needs_mfa = self.settings.require_mfa or request.state.user["mfa_enrolled"]
            if needs_mfa and not request.state.mfa_authenticated and path not in SELF_SERVICE:
                return JSONResponse(
                    {"detail": "MFA enrollment or sign-in is required"}, status_code=403
                )
            if (
                request.state.user["role"] in {"viewer", "auditor"}
                and path not in SELF_SERVICE
                and request.method not in ("GET", "HEAD", "OPTIONS")
            ):
                return JSONResponse({"detail": "Read-only workspace role"}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response
