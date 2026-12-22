"""Identity context assembly over native security, session and mail effects.

Keep these adapters out of application modules. Settings remain live and crypto
callbacks resolve their concrete native effects at call time.
"""

from __future__ import annotations

import secrets
import time
from collections.abc import Callable
from typing import cast

import openscope.infrastructure.persistence.sqlalchemy.database as db__database
import openscope.infrastructure.persistence.sqlalchemy.models as db__models
from openscope.identity.application.models import IdentityContext
from openscope.identity.application.ports import User
from openscope.infrastructure.persistence.sqlalchemy import identity_actions as actions
from openscope.infrastructure.persistence.sqlalchemy.identity_stores import IdentityStores
from openscope.infrastructure.security import identity_effects as security
from openscope.infrastructure.security import totp
from openscope.infrastructure.system.settings import Settings


class PasswordFunctions:
    """Implement consumed password operations with explicitly injected native KDF callbacks."""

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
    """Implement consumed security operations using native non-HTTP effects."""

    def __init__(self, database: db__database.Database, settings: Settings) -> None:
        """Retain the database and live configuration."""
        self.database = database
        self.settings = settings

    def mail_ready(self) -> None:
        """Retain encryption-key-before-mail checks and diagnostics."""
        security.mail_ready(self.settings)

    def second_factor(self, user: User, code: str | None) -> bool:
        """Keep concrete decryption/verification and optimistic user mutation."""
        return security.second_factor(cast(db__models.User, user), code, self.settings)

    def encrypt(self, value: str) -> str:
        """Use the existing encryption implementation."""
        return security.encrypt(self.settings, value)

    def new_secret(self) -> str:
        """Generate the original pyotp authenticator secret."""
        return totp.new_secret()

    def provisioning_uri(self, secret: str, email: str) -> str:
        """Retain the original account name and issuer."""
        return totp.provisioning_uri(secret, email)

    def throttle(self, key: str, *, limit: int) -> bool:
        """Apply the original atomic account bucket."""
        return actions.throttle(self.database, key, limit=limit)


def context(
    database: db__database.Database,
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
