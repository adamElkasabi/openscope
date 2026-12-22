"""Supplier application failure categories and caller-scoped consumed dependencies."""

from dataclasses import dataclass
from enum import StrEnum

from openscope.suppliers.application.evidence_ports import EvidenceIO, EvidenceStore
from openscope.suppliers.application.ports import (
    Clock,
    Entropy,
    Security,
    Settings,
    Store,
    Timestamps,
)


class SupplierFailureKind(StrEnum):
    """Existing workflow failure categories, independent of HTTP status codes."""

    TOO_LARGE = "too_large"
    UNSUPPORTED = "unsupported"
    INVALID = "invalid"
    MISSING = "missing"
    CONFLICT = "conflict"
    FORBIDDEN = "forbidden"
    UNAVAILABLE = "unavailable"


class SupplierFailure(Exception):
    """An existing supplier rejection with its exact original detail."""

    def __init__(self, kind: SupplierFailureKind, detail: str) -> None:
        """Retain category/detail without importing transport exceptions."""
        super().__init__(detail)
        self.kind = kind
        self.detail = detail


@dataclass(frozen=True)
class SupplierContext:
    """Borrow the caller's transaction and live dependencies; no implicit commit/close."""

    store: Store
    security: Security
    entropy: Entropy
    clock: Clock
    timestamps: Timestamps
    settings: Settings


@dataclass(frozen=True)
class EvidenceContext:
    """Borrow the same session, live configuration and byte operations for evidence."""

    store: "EvidenceStore"
    files: "EvidenceIO"
    settings: Settings
