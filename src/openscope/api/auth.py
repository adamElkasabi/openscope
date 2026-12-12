"""Closed-by-default workspace identity, TOTP MFA, verified recovery and revocable sessions."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from collections.abc import Awaitable, Callable
from typing import Any, Literal

import pyotp
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from starlette.types import ASGIApp

from openscope.api import db
from openscope.api import identity_security as security
from openscope.api.settings import Settings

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
        value = value.strip().lower()
        if (
            "@" not in value
            or "." not in value.rsplit("@", 1)[-1]
            or any(c.isspace() for c in value)
        ):
            raise ValueError("A valid email address is required")
        return value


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


def identity(user: db.User, session: Session) -> dict[str, Any]:
    workspace = session.get(db.Workspace, user.tenant_id)
    return {
        "id": user.id,
        "email": user.email,
        "role": user.role,
        "workspace_id": user.tenant_id,
        "workspace": workspace.name if workspace else "",
        "email_verified": user.email_verified,
        "mfa_enrolled": bool(user.mfa_ciphertext),
    }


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
        public = path in PUBLIC or path in {"/api/supplier-portal/request"}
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

    def require_auth() -> None:
        if not settings.auth_enabled:
            raise HTTPException(409, "Workspace identity is disabled")

    def current(s: Session, request: Request, *, admin: bool = False) -> db.User:
        require_auth()
        if not request.state.user:
            raise HTTPException(401, "Authentication required")
        user = s.get(db.User, request.state.user["id"])
        if not user or not user.is_active or (admin and user.role != "admin"):
            raise HTTPException(
                403, "Workspace administrator required" if admin else "Account unavailable"
            )
        db.bind_tenant(s, user.tenant_id)
        return user

    def issue(
        s: Session, user: db.User, response: Response, *, mfa: bool = False
    ) -> dict[str, Any]:
        token = secrets.token_urlsafe(32)
        s.add(
            db.LoginSession(
                token_hash=digest(token),
                user_id=user.id,
                expires_at=time.time() + settings.session_hours * 3600,
                mfa_authenticated=mfa,
            )
        )
        s.commit()
        response.set_cookie(
            COOKIE,
            token,
            httponly=True,
            secure=settings.cookie_secure,
            samesite="strict",
            max_age=settings.session_hours * 3600,
            path="/",
        )
        return {**identity(user, s), "mfa_required": settings.require_mfa}

    def verify_password(user: db.User, body: PasswordIn) -> None:
        if not password_matches(body.current_password, user.password_hash):
            raise HTTPException(401, "Invalid password or second factor")
        if user.mfa_ciphertext and not security.second_factor(user, body.totp_code, settings):
            raise HTTPException(401, "Invalid password or second factor")

    @api.post("/register", status_code=201)
    def register(body: Register, response: Response) -> dict[str, Any]:
        require_auth()
        if not settings.registration_enabled:
            raise HTTPException(
                403, "Workspace registration is disabled; contact your administrator"
            )
        if settings.require_verified_email:
            security.mail_ready(settings)
        with database.sessions() as s:
            workspace = db.Workspace(id=secrets.token_hex(16), name=body.workspace)
            s.add(workspace)
            s.flush()
            user = db.User(
                id=secrets.token_hex(16),
                email=body.email,
                password_hash=password_hash(body.password),
                tenant_id=workspace.id,
                role="admin",
                email_verified=False,
                is_active=True,
            )
            s.add(user)
            try:
                s.flush()
            except IntegrityError:
                s.rollback()
                raise HTTPException(409, "Account cannot be registered") from None
            security.audit(s, user, "workspace.registered")
            if settings.require_verified_email:
                security.queue_action(s, user, "verify", settings)
                s.commit()
                return {"verification_required": True}
            return issue(s, user, response)

    @api.post("/login")
    def login(body: Credentials, response: Response, request: Request) -> dict[str, Any]:
        require_auth()
        if not security.throttle(database, f"login-account:{body.email}", limit=8):
            raise HTTPException(
                429, "Too many authentication attempts", headers={"Retry-After": "600"}
            )
        with database.sessions() as s:
            user = s.scalar(select(db.User).where(db.User.email == body.email).with_for_update())
            valid = password_matches(body.password, user.password_hash if user else _DUMMY_HASH)
            if not user or not valid or not user.is_active:
                raise HTTPException(401, "Invalid credentials or second factor")
            if settings.require_verified_email and not user.email_verified:
                raise HTTPException(401, "Invalid credentials or second factor")
            mfa = False
            if user.mfa_ciphertext:
                mfa = security.second_factor(user, body.totp_code, settings)
                if not mfa:
                    raise HTTPException(401, "Invalid credentials or second factor")
            if user.password_hash.startswith("scrypt$"):
                user.password_hash = password_hash(body.password)
            old = request.cookies.get(COOKIE)
            previous = s.get(db.LoginSession, digest(old)) if old else None
            if previous:
                s.delete(previous)
            security.audit(s, user, "session.login", mfa=mfa)
            return issue(s, user, response, mfa=mfa)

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
        token = request.cookies.get(COOKIE)
        if token:
            with database.sessions() as s:
                row = s.get(db.LoginSession, digest(token))
                if row:
                    s.delete(row)
                    s.commit()
        response.delete_cookie(COOKIE, path="/")

    @api.get("/members")
    def members(request: Request) -> list[dict[str, Any]]:
        with database.sessions() as s:
            user = current(s, request, admin=True)
            return [
                {**identity(u, s), "is_active": u.is_active}
                for u in s.scalars(select(db.User).where(db.User.tenant_id == user.tenant_id))
            ]

    @api.post("/members", status_code=201)
    def add_member(body: MemberIn, request: Request) -> dict[str, Any]:
        # Compatibility path, still restricted to admins. Verified deployments send activation.
        with database.sessions() as s:
            admin = current(s, request, admin=True)
            if settings.require_verified_email:
                security.mail_ready(settings)
            user = db.User(
                id=secrets.token_hex(16),
                email=body.email,
                password_hash=password_hash(body.password),
                tenant_id=admin.tenant_id,
                role=body.role,
                email_verified=False,
                is_active=True,
            )
            s.add(user)
            try:
                s.flush()
                if settings.require_verified_email:
                    security.queue_action(s, user, "activate", settings)
                security.audit(s, admin, "member.created", member_id=user.id, role=user.role)
                s.commit()
            except IntegrityError:
                raise HTTPException(409, "Account cannot be registered") from None
            return identity(user, s)

    @api.post("/invitations", status_code=201)
    def invite_member(body: InviteIn, request: Request) -> dict[str, str]:
        with database.sessions() as s:
            admin = current(s, request, admin=True)
            security.mail_ready(settings)
            user = db.User(
                id=secrets.token_hex(16),
                email=body.email,
                password_hash=password_hash(secrets.token_urlsafe(48)),
                tenant_id=admin.tenant_id,
                role=body.role,
                email_verified=False,
                is_active=True,
            )
            s.add(user)
            try:
                s.flush()
                security.queue_action(s, user, "activate", settings)
                security.audit(s, admin, "member.invited", member_id=user.id, role=user.role)
                s.commit()
            except IntegrityError:
                raise HTTPException(409, "Account cannot be invited") from None
            return {"status": "invitation_queued"}

    @api.post("/members/{user_id}/disable", status_code=204)
    def disable_member(user_id: str, request: Request) -> None:
        with database.sessions() as s:
            admin = current(s, request, admin=True)
            target = s.scalar(
                select(db.User).where(db.User.id == user_id, db.User.tenant_id == admin.tenant_id)
            )
            if not target:
                raise HTTPException(404, "Member not found")
            if target.id == admin.id:
                raise HTTPException(409, "Cannot disable your own administrator account")
            target.is_active = False
            security.revoke_sessions(s, target.id)
            security.audit(s, admin, "member.disabled", member_id=target.id)
            s.commit()

    @api.post("/mfa/setup")
    def mfa_setup(body: PasswordIn, request: Request) -> dict[str, str]:
        with database.sessions() as s:
            user = current(s, request)
            verify_password(user, body)
            if user.mfa_ciphertext:
                raise HTTPException(409, "MFA is already enrolled")
            secret = pyotp.random_base32()
            enrollment = s.get(db.MFAEnrollment, user.id)
            if enrollment:
                s.delete(enrollment)
                s.flush()
            s.add(
                db.MFAEnrollment(
                    user_id=user.id,
                    ciphertext=security.encrypt(settings, secret),
                    expires_at=time.time() + 300,
                )
            )
            security.audit(s, user, "mfa.setup_started")
            s.commit()
            return {
                "secret": secret,
                "uri": pyotp.TOTP(secret).provisioning_uri(
                    name=user.email, issuer_name="OpenScope"
                ),
            }

    @api.post("/mfa/confirm")
    def mfa_confirm(body: CodeIn, request: Request, response: Response) -> dict[str, Any]:
        with database.sessions() as s:
            user = current(s, request)
            enrollment = s.get(db.MFAEnrollment, user.id)
            if not enrollment or enrollment.expires_at <= time.time() or user.mfa_ciphertext:
                raise HTTPException(400, "MFA setup expired or unavailable")
            # Validation consumes a time step on the user. Only commit after success.
            user.mfa_ciphertext = enrollment.ciphertext
            user.mfa_last_step = -1
            if not security.second_factor(user, body.code, settings):
                raise HTTPException(401, "Invalid authenticator code")
            codes = [secrets.token_hex(6) for _ in range(10)]
            user.recovery_hashes = [digest(f"recovery:{user.id}:{code}") for code in codes]
            s.delete(enrollment)
            security.revoke_sessions(s, user.id)
            security.audit(s, user, "mfa.enrolled")
            result = issue(s, user, response, mfa=True)
            return {"user": result, "recovery_codes": codes}

    @api.post("/mfa/disable")
    def mfa_disable(body: PasswordIn, request: Request, response: Response) -> dict[str, Any]:
        with database.sessions() as s:
            user = current(s, request)
            verify_password(user, body)
            user.mfa_ciphertext = None
            user.mfa_last_step = -1
            user.recovery_hashes = []
            security.revoke_sessions(s, user.id)
            security.audit(s, user, "mfa.disabled")
            return issue(s, user, response)

    @api.post("/password")
    def change_password(
        body: ChangePassword, request: Request, response: Response
    ) -> dict[str, Any]:
        with database.sessions() as s:
            user = current(s, request)
            verify_password(user, body)
            user.password_hash = password_hash(body.new_password)
            security.revoke_sessions(s, user.id)
            security.audit(s, user, "password.changed")
            return issue(s, user, response, mfa=bool(user.mfa_ciphertext))

    @api.post("/recovery/request", status_code=202)
    def recovery_request(body: EmailIn) -> dict[str, str]:
        require_auth()
        security.mail_ready(settings)
        with database.sessions() as s:
            user = s.scalar(select(db.User).where(db.User.email == body.email))
            if user and user.email_verified and user.is_active:
                security.queue_action(s, user, "reset", settings)
                security.audit(s, user, "password.recovery_requested")
                s.commit()
        return {"status": "If the account is eligible, an email will be sent"}

    @api.post("/verification/request", status_code=202)
    def verification_request(body: EmailIn) -> dict[str, str]:
        require_auth()
        security.mail_ready(settings)
        with database.sessions() as s:
            user = s.scalar(select(db.User).where(db.User.email == body.email))
            if user and not user.email_verified and user.is_active:
                security.queue_action(s, user, "verify", settings)
                s.commit()
        return {"status": "If the account is eligible, an email will be sent"}

    @api.post("/verification/complete")
    def verification_complete(body: TokenIn) -> dict[str, str]:
        require_auth()
        with database.sessions() as s:
            row, user = security.action(s, body.token, "verify")
            user.email_verified, row.used_at = True, time.time()
            security.audit(s, user, "email.verified")
            s.commit()
            return {"status": "Email verified. Sign in to continue."}

    def set_password_with_token(body: ResetIn, purpose: str) -> dict[str, str]:
        require_auth()
        with database.sessions() as s:
            row, user = security.action(s, body.token, purpose)
            if user.mfa_ciphertext and not security.second_factor(user, body.totp_code, settings):
                raise HTTPException(401, "A valid authenticator or recovery code is required")
            user.password_hash, row.used_at = password_hash(body.new_password), time.time()
            if purpose == "activate":
                user.email_verified = True
            security.revoke_sessions(s, user.id)
            security.audit(s, user, "password.reset" if purpose == "reset" else "member.activated")
            s.commit()
            return {"status": "Password set. Sign in to continue."}

    @api.post("/recovery/complete")
    def recovery_complete(body: ResetIn) -> dict[str, str]:
        return set_password_with_token(body, "reset")

    @api.post("/activate")
    def activate(body: ResetIn) -> dict[str, str]:
        return set_password_with_token(body, "activate")

    @api.get("/sessions")
    def sessions(request: Request) -> list[dict[str, Any]]:
        with database.sessions() as s:
            user = current(s, request)
            token = request.cookies.get(COOKIE, "")
            return [
                {
                    "expires_at": row.expires_at,
                    "current": row.token_hash == digest(token),
                    "mfa_authenticated": row.mfa_authenticated,
                }
                for row in s.scalars(
                    select(db.LoginSession).where(
                        db.LoginSession.user_id == user.id, db.LoginSession.expires_at > time.time()
                    )
                )
            ]

    @api.post("/sessions/revoke", status_code=204)
    def revoke_all(request: Request, response: Response) -> None:
        with database.sessions() as s:
            user = current(s, request)
            security.revoke_sessions(s, user.id)
            security.audit(s, user, "session.revoked_all")
            s.commit()
        response.delete_cookie(COOKIE, path="/")

    @api.get("/events")
    def events(request: Request) -> list[dict[str, Any]]:
        with database.sessions() as s:
            current(s, request, admin=True)
            return [
                {
                    "actor_id": row.actor_id,
                    "event": row.event,
                    "occurred_at": row.occurred_at.isoformat(),
                    "details": row.details,
                }
                for row in s.scalars(
                    select(db.SecurityEvent).order_by(db.SecurityEvent.id.desc()).limit(200)
                )
            ]

    return api
