"""Closed-by-default workspace identity, TOTP MFA, verified recovery and revocable sessions."""

from __future__ import annotations

import time

from fastapi import APIRouter
from sqlalchemy.exc import SQLAlchemyError
from starlette.types import ASGIApp

from openscope.api import db
from openscope.api import identity_security as security
from openscope.api.identity_composition import ResponseCookies, context
from openscope.api.identity_store import identity as identity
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
    """Temporary historical factory signature; actual endpoints are native."""
    from openscope.interfaces.api.routes.identity import router as native_router

    return native_router(
        context(
            database,
            settings,
            hash_password=lambda value: password_hash(value),
            match_password=lambda value, encoded: password_matches(value, encoded),
            dummy_hash=_DUMMY_HASH,
        ),
        settings,
        lambda response: ResponseCookies(response, settings),
        lambda: (
            "postgresql-forced-rls"
            if database.engine.dialect.name == "postgresql"
            else "orm-only-sqlite"
        ),
    )
