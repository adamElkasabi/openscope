"""Immutable values produced by existing identity policies, not ORM entities."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RateWindow:
    """Hashed fixed-window identity and retention/cleanup decisions for one observation."""

    key: str
    expires_at: float
    cleanup_due: bool


@dataclass(frozen=True)
class ActionMail:
    """Plaintext identity-action content to be encrypted and queued by the caller."""

    subject: str
    body: str
