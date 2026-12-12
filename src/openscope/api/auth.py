"""Workspace authentication. Passwords: scrypt. Session tokens: opaque, hashed at rest."""

import hashlib
import hmac
import secrets
import time
from collections.abc import Awaitable, Callable
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from starlette.types import ASGIApp

from openscope.api import db
from openscope.api.settings import Settings

COOKIE = "openscope_session"
PUBLIC = {
    "/api/health",
    "/api/meta",
    "/api/auth/login",
    "/api/auth/register",
    "/api/auth/me",
    "/api/auth/logout",
    "/api/openapi.json",
}


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def password_hash(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    key = hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1)
    return f"scrypt${salt}${key.hex()}"


def password_matches(password: str, encoded: str) -> bool:
    return hmac.compare_digest(password_hash(password, encoded.split("$")[1]), encoded)


_DUMMY_HASH = password_hash("dummy-password", "0" * 32)


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=256)

    @field_validator("email")
    @classmethod
    def email_valid(cls, value: str) -> str:
        value = value.strip().lower()
        if "@" not in value or "." not in value.rsplit("@", 1)[-1]:
            raise ValueError("A valid email address is required")
        return value


class Register(Credentials):
    workspace: str = Field(min_length=1, max_length=200)


class MemberIn(Credentials):
    role: Literal["admin", "member", "viewer"] = "member"


def identity(user: db.User, session: Session) -> dict[str, Any]:
    workspace = session.get(db.Workspace, user.tenant_id)
    return {
        "id": user.id,
        "email": user.email,
        "role": user.role,
        "workspace_id": user.tenant_id,
        "workspace": workspace.name if workspace else "",
    }


class AuthMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp, database: db.Database, settings: Settings) -> None:
        super().__init__(app)
        self.database, self.settings = database, settings
        self.attempts: dict[str, list[float]] = {}

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        path = request.url.path
        request.state.tenant_id = "legacy"
        request.state.user = None
        if not self.settings.auth_enabled or not path.startswith("/api/"):
            return await call_next(request)
        # SameSite=Strict plus Origin verification on state changes. No trust in forwarded host.
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            allowed = set(self.settings.cors_origins) | {str(request.base_url).rstrip("/")}
            if origin and origin not in allowed:
                return JSONResponse({"detail": "Cross-origin write rejected"}, status_code=403)
            if request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse({"detail": "Cross-site write rejected"}, status_code=403)
        if path in {"/api/auth/login", "/api/auth/register"} and request.method == "POST":
            now = time.time()
            ip = request.client.host if request.client else "unknown"
            if len(self.attempts) > 10000:
                self.attempts = {k: v for k, v in self.attempts.items() if v[-1] > now - 600}
            hits = [t for t in self.attempts.get(ip, []) if t > now - 600]
            self.attempts[ip] = hits
            if len(hits) >= 20:
                return JSONResponse(
                    {"detail": "Too many authentication attempts"},
                    status_code=429,
                    headers={"Retry-After": "600"},
                )
            hits.append(now)
        token = request.cookies.get(COOKIE)
        if token:
            with self.database.sessions() as s:
                login = s.get(db.LoginSession, digest(token))
                if login and login.expires_at > time.time():
                    user = s.get(db.User, login.user_id)
                    if user:
                        request.state.user = identity(user, s)
                        request.state.tenant_id = user.tenant_id
        if path not in PUBLIC and not path.startswith("/api/supplier-portal/"):
            if request.state.user is None:
                return JSONResponse({"detail": "Authentication required"}, status_code=401)
            if request.state.user["role"] == "viewer" and request.method not in (
                "GET",
                "HEAD",
                "OPTIONS",
            ):
                return JSONResponse({"detail": "Read-only workspace role"}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response


def router(database: db.Database, settings: Settings) -> APIRouter:
    api = APIRouter(prefix="/api/auth", tags=["authentication"])

    def require_auth() -> None:
        if not settings.auth_enabled:
            raise HTTPException(409, "Enable OPENSCOPE_AUTH_ENABLED=1 to use workspaces")

    def issue(s: Session, user: db.User, response: Response) -> dict[str, Any]:
        token = secrets.token_urlsafe(32)
        s.add(
            db.LoginSession(
                token_hash=digest(token),
                user_id=user.id,
                expires_at=time.time() + settings.session_hours * 3600,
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
        return identity(user, s)

    @api.post("/register", status_code=201)
    def register(body: Register, response: Response) -> dict[str, Any]:
        require_auth()
        if not settings.registration_enabled:
            raise HTTPException(403, "Workspace registration is disabled")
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
            )
            s.add(user)
            try:
                s.flush()
            except IntegrityError:
                s.rollback()
                raise HTTPException(409, "Account cannot be registered") from None
            return issue(s, user, response)

    @api.post("/login")
    def login(body: Credentials, response: Response, request: Request) -> dict[str, Any]:
        require_auth()
        with database.sessions() as s:
            user = s.scalar(select(db.User).where(db.User.email == body.email))
            # Perform the same expensive KDF for unknown accounts.
            encoded = user.password_hash if user else _DUMMY_HASH
            valid = password_matches(body.password, encoded)
            if not user or not valid:
                raise HTTPException(401, "Invalid email or password")
            old = request.cookies.get(COOKIE)
            previous = s.get(db.LoginSession, digest(old)) if old else None
            if previous:
                s.delete(previous)
            return issue(s, user, response)

    @api.get("/me")
    def me(request: Request) -> dict[str, Any]:
        return {"auth_enabled": settings.auth_enabled, "user": request.state.user}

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
        require_auth()
        if not request.state.user or request.state.user["role"] != "admin":
            raise HTTPException(403, "Workspace administrator required")
        with database.sessions() as s:
            return [
                identity(u, s)
                for u in s.scalars(
                    select(db.User).where(db.User.tenant_id == request.state.tenant_id)
                )
            ]

    @api.post("/members", status_code=201)
    def add_member(body: MemberIn, request: Request) -> dict[str, Any]:
        require_auth()
        if not request.state.user or request.state.user["role"] != "admin":
            raise HTTPException(403, "Workspace administrator required")
        with database.sessions() as s:
            user = db.User(
                id=secrets.token_hex(16),
                email=body.email,
                password_hash=password_hash(body.password),
                tenant_id=request.state.tenant_id,
                role=body.role,
            )
            s.add(user)
            try:
                s.commit()
            except IntegrityError:
                raise HTTPException(409, "Account cannot be registered") from None
            return identity(user, s)

    return api
