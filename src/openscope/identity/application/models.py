"""Transport-independent identity failures and request-independent dependency bundle."""

from dataclasses import dataclass
from enum import StrEnum

from openscope.identity.application.ports import Entropy, Passwords, Security, Settings, Stores
from openscope.identity.domain.ports import Clock


class FailureKind(StrEnum):
    """Application failure categories; HTTP status mapping belongs to the interface."""

    INVALID = "invalid"
    UNAUTHENTICATED = "unauthenticated"
    FORBIDDEN = "forbidden"
    MISSING = "missing"
    CONFLICT = "conflict"
    THROTTLED = "throttled"
    UNAVAILABLE = "unavailable"


class IdentityFailure(Exception):
    """An existing identity failure with optional retry delay, independent of HTTP."""

    def __init__(self, kind: FailureKind, detail: str, *, retry_after: int | None = None) -> None:
        """Retain the stable detail, failure category and optional retry delay."""
        super().__init__(detail)
        self.kind = kind
        self.detail = detail
        self.retry_after = retry_after


class IdentityConflict(Exception):
    """Persistence uniqueness conflict translated only inside a requested boundary."""


@dataclass(frozen=True)
class IdentityContext:
    """Live configuration and explicitly supplied workflow dependencies, never globals."""

    stores: Stores
    passwords: Passwords
    security: Security
    entropy: Entropy
    clock: Clock
    settings: Settings
