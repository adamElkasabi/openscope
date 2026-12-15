"""Temporary identity composition; concrete security/mail owners live in infrastructure.

Keep these adapters out of application modules. Settings remain live and crypto
callbacks resolve their original API functions at call time, preserving patch seams.
"""

from __future__ import annotations

import secrets
import time
from collections.abc import Callable
from typing import cast

from fastapi import Response

from openscope.api import db
from openscope.api import identity_security as security
from openscope.api.identity_errors import identity_errors_from_security
from openscope.api.identity_store import IdentityStores
from openscope.identity.application.models import IdentityContext
from openscope.identity.application.ports import User
from openscope.infrastructure.security import totp
from openscope.infrastructure.system.settings import Settings


class PasswordFunctions:
    """Retain consumed callbacks and old patch seams for the extracted KDF adapter."""

    def __init__(
        self,
        hash_password: Callable[[str], str],
        match_password: Callable[[str, str], bool],
        dummy_hash: str,
    ) -> None:
        """Retain callbacks and the original fixed dummy hash."""
        self._hash = hash_password
        self._matches = match_password
        self.dummy_hash = dummy_hash

    def hash(self, password: str) -> str:
        """Call the original versioned password encoder."""
        return self._hash(password)

    def matches(self, password: str, encoded: str) -> bool:
        """Call the original current/historical password verifier."""
        return self._matches(password, encoded)


class SecurityBindings:
    """Bridge existing API security helpers to consumed application operations."""

    def __init__(self, database: db.Database, settings: Settings) -> None:
        """Retain the database and live configuration."""
        self.database = database
        self.settings = settings

    def mail_ready(self) -> None:
        """Retain encryption-key-before-mail checks and diagnostics."""
        with identity_errors_from_security():
            security.mail_ready(self.settings)

    def second_factor(self, user: User, code: str | None) -> bool:
        """Keep concrete decryption/verification and optimistic user mutation."""
        with identity_errors_from_security():
            return security.second_factor(cast(db.User, user), code, self.settings)

    def encrypt(self, value: str) -> str:
        """Use the existing encryption implementation."""
        with identity_errors_from_security():
            return security.encrypt(self.settings, value)

    def new_secret(self) -> str:
        """Generate the original pyotp authenticator secret."""
        return totp.new_secret()

    def provisioning_uri(self, secret: str, email: str) -> str:
        """Retain the original account name and issuer."""
        return totp.provisioning_uri(secret, email)

    def throttle(self, key: str, *, limit: int) -> bool:
        """Apply the original atomic account bucket."""
        return security.throttle(self.database, key, limit=limit)


class ResponseCookies:
    """Write cookie effects at the application's explicit post-commit point."""

    def __init__(self, response: Response, settings: Settings) -> None:
        """Retain the actual response and live secure-cookie configuration."""
        self.response = response
        self.settings = settings

    def set(self, token: str, max_age: int) -> None:
        """Retain the exact HttpOnly/Secure/SameSite/path/max-age attributes."""
        self.response.set_cookie(
            "openscope_session",
            token,
            httponly=True,
            secure=self.settings.cookie_secure,
            samesite="strict",
            max_age=max_age,
            path="/",
        )

    def delete(self) -> None:
        """Retain the exact deletion attributes."""
        self.response.delete_cookie("openscope_session", path="/")


def context(
    database: db.Database,
    settings: Settings,
    *,
    hash_password: Callable[[str], str],
    match_password: Callable[[str, str], bool],
    dummy_hash: str,
) -> IdentityContext:
    """Wire the existing dependencies without new I/O or snapshots of settings."""
    return IdentityContext(
        IdentityStores(database, settings),
        PasswordFunctions(hash_password, match_password, dummy_hash),
        SecurityBindings(database, settings),
        secrets,
        time,
        settings,
    )
