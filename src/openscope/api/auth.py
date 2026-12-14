"""Closed-by-default workspace identity, TOTP MFA, verified recovery and revocable sessions."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from collections.abc import Awaitable, Callable
from typing import Any, Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from starlette.types import ASGIApp

from openscope.api import db
from openscope.api import identity_security as security
from openscope.api.identity_composition import ResponseCookies, context
from openscope.api.identity_errors import identity_errors
from openscope.api.identity_store import identity as identity
from openscope.api.settings import Settings
from openscope.identity.application import commands, enrollment, provisioning, recovery
from openscope.identity.application import sessions as session_use_cases
from openscope.identity.domain.policies import normalize_email

COOKIE = "openscope_session"
digest = security.digest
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


def password_hash(password: str, salt: str | None = None) -> str:
    """PBKDF2-HMAC-SHA256 at 600,000 iterations; explicit versioned encoding."""
    salt = salt or secrets.token_hex(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 600000)
    return f"pbkdf2-sha256$600000${salt}${key.hex()}"


def password_matches(password: str, encoded: str) -> bool:
    try:
        parts = encoded.split("$")
        if len(parts) == 4 and parts[:2] == ["pbkdf2-sha256", "600000"]:
            candidate = password_hash(password, parts[2])
        elif len(parts) == 3 and parts[0] == "scrypt":
            # Read historical hashes; successful login upgrades to the current KDF.
            key = hashlib.scrypt(password.encode(), salt=parts[1].encode(), n=16384, r=8, p=1)
            candidate = f"scrypt${parts[1]}${key.hex()}"
        else:
            return False
        return hmac.compare_digest(candidate, encoded)
    except (IndexError, ValueError):
        return False


_DUMMY_HASH = password_hash("dummy-password", "0" * 32)


class EmailIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)

    @field_validator("email")
    @classmethod
    def email_valid(cls, value: str) -> str:
        return normalize_email(value)


class Credentials(EmailIn):
    password: str = Field(min_length=12, max_length=256)
    totp_code: str | None = Field(default=None, max_length=32)


class Register(Credentials):
    workspace: str = Field(min_length=1, max_length=200)


class MemberIn(Credentials):
    role: Literal["admin", "member", "viewer"] = "member"


class InviteIn(EmailIn):
    role: Literal["admin", "member", "viewer"] = "member"


class PasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    totp_code: str | None = Field(default=None, max_length=32)


class ChangePassword(PasswordIn):
    new_password: str = Field(min_length=12, max_length=256)


class CodeIn(BaseModel):
    code: str = Field(min_length=6, max_length=32)


class TokenIn(BaseModel):
    token: str = Field(min_length=20, max_length=128)


class ResetIn(TokenIn):
    new_password: str = Field(min_length=12, max_length=256)
    totp_code: str | None = Field(default=None, max_length=32)


class AuthMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp, database: db.Database, settings: Settings) -> None:
        super().__init__(app)
        self.database, self.settings = database, settings

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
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
                allowed_request = security.throttle(self.database, f"identity-ip:{ip}", limit=30)
            except SQLAlchemyError:
                return JSONResponse({"detail": "Identity service unavailable"}, status_code=503)
            if not allowed_request:
                return JSONResponse(
                    {"detail": "Too many authentication attempts"},
                    status_code=429,
                    headers={"Retry-After": "600"},
                )
        token = request.cookies.get(COOKIE)
        if token and len(token) <= 128:
            with self.database.sessions() as s:
                login = s.get(db.LoginSession, digest(token))
                if login and login.expires_at > time.time():
                    user = s.get(db.User, login.user_id)
                    if (
                        user
                        and user.is_active
                        and (user.email_verified or not self.settings.require_verified_email)
                    ):
                        request.state.user = identity(user, s)
                        request.state.tenant_id = user.tenant_id
                        request.state.mfa_authenticated = login.mfa_authenticated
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
                request.state.user["role"] == "viewer"
                and path not in SELF_SERVICE
                and request.method not in ("GET", "HEAD", "OPTIONS")
            ):
                return JSONResponse({"detail": "Read-only workspace role"}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response


def router(database: db.Database, settings: Settings) -> APIRouter:
    api = APIRouter(prefix="/api/auth", tags=["authentication"])
    deps = context(
        database,
        settings,
        hash_password=lambda value: password_hash(value),
        match_password=lambda value, encoded: password_matches(value, encoded),
        dummy_hash=_DUMMY_HASH,
    )

    @api.post("/register", status_code=201)
    def register(body: Register, response: Response) -> dict[str, Any]:
        with identity_errors():
            return provisioning.register(
                deps,
                commands.Registration(**body.model_dump()),
                ResponseCookies(response, settings),
            )

    @api.post("/login")
    def login(body: Credentials, response: Response, request: Request) -> dict[str, Any]:
        with identity_errors():
            return session_use_cases.login(
                deps,
                commands.Credentials(**body.model_dump()),
                ResponseCookies(response, settings),
                request.cookies.get(COOKIE),
            )

    @api.get("/me")
    def me(request: Request) -> dict[str, Any]:
        return {
            "auth_enabled": settings.auth_enabled,
            "user": request.state.user,
            "registration_enabled": settings.registration_enabled,
            "require_mfa": settings.require_mfa,
            "mfa_authenticated": request.state.mfa_authenticated,
            "email_delivery_configured": bool(settings.smtp_host and settings.mail_from),
            "database_isolation": (
                "postgresql-forced-rls"
                if database.engine.dialect.name == "postgresql"
                else "orm-only-sqlite"
            ),
        }

    @api.post("/logout", status_code=204)
    def logout(request: Request, response: Response) -> None:
        with identity_errors():
            session_use_cases.logout(
                deps, request.cookies.get(COOKIE), ResponseCookies(response, settings)
            )

    @api.get("/members")
    def members(request: Request) -> list[dict[str, Any]]:
        with identity_errors():
            return provisioning.members(deps, request.state.user)

    @api.post("/members", status_code=201)
    def add_member(body: MemberIn, request: Request) -> dict[str, Any]:
        # Compatibility path, still restricted to admins. Verified deployments send activation.
        with identity_errors():
            return provisioning.add_member(
                deps, commands.Member(**body.model_dump()), request.state.user
            )

    @api.post("/invitations", status_code=201)
    def invite_member(body: InviteIn, request: Request) -> dict[str, str]:
        with identity_errors():
            return provisioning.invite_member(
                deps, commands.Invitation(**body.model_dump()), request.state.user
            )

    @api.post("/members/{user_id}/disable", status_code=204)
    def disable_member(user_id: str, request: Request) -> None:
        with identity_errors():
            provisioning.disable_member(deps, user_id, request.state.user)

    @api.post("/mfa/setup")
    def mfa_setup(body: PasswordIn, request: Request) -> dict[str, str]:
        with identity_errors():
            return enrollment.mfa_setup(
                deps, commands.PasswordChallenge(**body.model_dump()), request.state.user
            )

    @api.post("/mfa/confirm")
    def mfa_confirm(body: CodeIn, request: Request, response: Response) -> dict[str, Any]:
        with identity_errors():
            return enrollment.mfa_confirm(
                deps,
                commands.Code(**body.model_dump()),
                request.state.user,
                ResponseCookies(response, settings),
            )

    @api.post("/mfa/disable")
    def mfa_disable(body: PasswordIn, request: Request, response: Response) -> dict[str, Any]:
        with identity_errors():
            return enrollment.mfa_disable(
                deps,
                commands.PasswordChallenge(**body.model_dump()),
                request.state.user,
                ResponseCookies(response, settings),
            )

    @api.post("/password")
    def change_password(
        body: ChangePassword, request: Request, response: Response
    ) -> dict[str, Any]:
        with identity_errors():
            return enrollment.change_password(
                deps,
                commands.PasswordChange(**body.model_dump()),
                request.state.user,
                ResponseCookies(response, settings),
            )

    @api.post("/recovery/request", status_code=202)
    def recovery_request(body: EmailIn) -> dict[str, str]:
        with identity_errors():
            return recovery.recovery_request(deps, commands.Email(**body.model_dump()))

    @api.post("/verification/request", status_code=202)
    def verification_request(body: EmailIn) -> dict[str, str]:
        with identity_errors():
            return recovery.verification_request(deps, commands.Email(**body.model_dump()))

    @api.post("/verification/complete")
    def verification_complete(body: TokenIn) -> dict[str, str]:
        with identity_errors():
            return recovery.verification_complete(deps, commands.Token(**body.model_dump()))

    @api.post("/recovery/complete")
    def recovery_complete(body: ResetIn) -> dict[str, str]:
        with identity_errors():
            return recovery.recovery_complete(deps, commands.Reset(**body.model_dump()))

    @api.post("/activate")
    def activate(body: ResetIn) -> dict[str, str]:
        with identity_errors():
            return recovery.activate(deps, commands.Reset(**body.model_dump()))

    @api.get("/sessions")
    def sessions(request: Request) -> list[dict[str, Any]]:
        with identity_errors():
            return session_use_cases.sessions(
                deps, request.state.user, request.cookies.get(COOKIE, "")
            )

    @api.post("/sessions/revoke", status_code=204)
    def revoke_all(request: Request, response: Response) -> None:
        with identity_errors():
            session_use_cases.revoke_all(
                deps, request.state.user, ResponseCookies(response, settings)
            )

    @api.get("/events")
    def events(request: Request) -> list[dict[str, Any]]:
        with identity_errors():
            return session_use_cases.events(deps, request.state.user)

    return api
