"""Closed-by-default workspace identity, TOTP MFA, verified recovery and revocable sessions."""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Request, Response
from sqlalchemy.exc import SQLAlchemyError
from starlette.types import ASGIApp

from openscope.api import db
from openscope.api import identity_security as security
from openscope.api.identity_composition import ResponseCookies, context
from openscope.api.identity_errors import identity_errors
from openscope.api.identity_store import identity as identity
from openscope.identity.application import commands, enrollment, provisioning, recovery
from openscope.identity.application import sessions as session_use_cases
from openscope.infrastructure.persistence.sqlalchemy import (
    authentication as authentication_repository,
)
from openscope.infrastructure.security import passwords
from openscope.infrastructure.system.settings import Settings
from openscope.interfaces.api.middleware.authentication import COOKIE as COOKIE
from openscope.interfaces.api.middleware.authentication import PUBLIC as PUBLIC
from openscope.interfaces.api.middleware.authentication import SELF_SERVICE as SELF_SERVICE
from openscope.interfaces.api.middleware.authentication import AuthenticationBindings
from openscope.interfaces.api.middleware.authentication import (
    AuthMiddleware as NativeAuthMiddleware,
)
from openscope.interfaces.api.schemas.identity import ChangePassword as ChangePassword
from openscope.interfaces.api.schemas.identity import CodeIn as CodeIn
from openscope.interfaces.api.schemas.identity import Credentials as Credentials
from openscope.interfaces.api.schemas.identity import EmailIn as EmailIn
from openscope.interfaces.api.schemas.identity import InviteIn as InviteIn
from openscope.interfaces.api.schemas.identity import MemberIn as MemberIn
from openscope.interfaces.api.schemas.identity import PasswordIn as PasswordIn
from openscope.interfaces.api.schemas.identity import Register as Register
from openscope.interfaces.api.schemas.identity import ResetIn as ResetIn
from openscope.interfaces.api.schemas.identity import TokenIn as TokenIn

digest = security.digest


def password_hash(password: str, salt: str | None = None) -> str:
    """Temporary old import/pickle entry; concrete encoder lives in infrastructure."""
    return passwords.password_hash(password, salt)


def password_matches(password: str, encoded: str) -> bool:
    """Retain the dynamic old password_hash patch seam until Step 13."""
    return passwords.password_matches(password, encoded, hash_password=password_hash)


_DUMMY_HASH = passwords.DUMMY_HASH


def middleware_bindings(database: db.Database) -> AuthenticationBindings:
    """Temporary composition: preserve historical patch seams as late-bound callbacks."""
    return AuthenticationBindings(
        throttle=lambda key: security.throttle(database, key, limit=30),
        load_session=lambda token, verified, state: authentication_repository.load_session(
            database,
            token,
            verified,
            state,
            digest=lambda value: digest(value),
            clock=lambda: time.time(),
            project=lambda user, session: identity(user, session),
        ),
        unavailable_errors=(SQLAlchemyError,),
    )


class AuthMiddleware(NativeAuthMiddleware):
    """Temporary historical constructor only; HTTP implementation is the native owner."""

    def __init__(self, app: ASGIApp, database: db.Database, settings: Settings) -> None:
        """Retain the old signature and live database attribute until Step13 deletion."""
        super().__init__(app, settings, middleware_bindings(database))
        self.database = database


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
