"""Fernet identity/evidence encoding with live configuration and non-HTTP failures."""

from collections.abc import Callable
from typing import Protocol

from cryptography.fernet import Fernet, InvalidToken

from openscope.identity.application.models import FailureKind, IdentityFailure


class EncryptionConfiguration(Protocol):
    """Only the live encryption key consumed by this adapter."""

    @property
    def security_key(self) -> str | None:
        """Return the current configured Fernet key, never a cached snapshot."""
        ...


def cipher(settings: EncryptionConfiguration) -> Fernet:
    """Construct the current configured cipher with stable availability diagnostics."""
    if not settings.security_key:
        raise IdentityFailure(FailureKind.UNAVAILABLE, "Identity encryption key is not configured")
    try:
        return Fernet(settings.security_key.encode())
    except (ValueError, TypeError):
        raise IdentityFailure(
            FailureKind.UNAVAILABLE, "Identity encryption key is invalid"
        ) from None


def encrypt(
    settings: EncryptionConfiguration,
    value: str,
    *,
    cipher_factory: Callable[[EncryptionConfiguration], Fernet] = cipher,
) -> str:
    """Encode UTF-8 using the existing Fernet token format."""
    return cipher_factory(settings).encrypt(value.encode()).decode()


def decrypt(
    settings: EncryptionConfiguration,
    value: str,
    *,
    cipher_factory: Callable[[EncryptionConfiguration], Fernet] = cipher,
) -> str:
    """Decode existing UTF-8 tokens; only InvalidToken becomes an unavailable failure."""
    try:
        return cipher_factory(settings).decrypt(value.encode()).decode()
    except InvalidToken:
        raise IdentityFailure(
            FailureKind.UNAVAILABLE, "Identity secret cannot be decrypted"
        ) from None
