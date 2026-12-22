"""Live identity crypto/MFA/mail readiness effects with transport-independent failures."""

from __future__ import annotations

import time

from cryptography.fernet import Fernet

from openscope.identity.application.models import FailureKind, IdentityFailure
from openscope.identity.application.ports import User
from openscope.identity.domain.policies import (
    IdentityConfigurationError,
    require_mail_configuration,
)
from openscope.identity.domain.policies import digest as digest
from openscope.infrastructure.security import identity_secrets, totp
from openscope.infrastructure.system.settings import Settings


def cipher(settings: Settings) -> Fernet:
    """Resolve the current configured identity/evidence encryption key."""
    return identity_secrets.cipher(settings)


def encrypt(settings: Settings, value: str) -> str:
    """Encrypt the existing UTF-8 string format using the live cipher effect."""
    return identity_secrets.encrypt(settings, value, cipher_factory=lambda _: cipher(settings))


def decrypt(settings: Settings, value: str) -> str:
    """Decrypt the existing UTF-8 format with native unavailable failures."""
    return identity_secrets.decrypt(settings, value, cipher_factory=lambda _: cipher(settings))


def second_factor(user: User, code: str | None, settings: Settings) -> bool:
    """Verify against the transaction user using explicit native decryption and clock effects."""
    return totp.second_factor(
        user, code, decrypt_secret=lambda value: decrypt(settings, value), clock=time
    )


def mail_ready(settings: Settings) -> None:
    """Check encryption before mail configuration, retaining diagnostic precedence."""
    cipher(settings)
    try:
        require_mail_configuration(settings)
    except IdentityConfigurationError as error:
        raise IdentityFailure(FailureKind.UNAVAILABLE, str(error)) from None
