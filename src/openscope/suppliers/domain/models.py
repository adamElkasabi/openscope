"""Allocation failures and a frozen plan wrapper around existing JSON line snapshots."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class AllocationFailureKind(StrEnum):
    """Policy failure categories; HTTP status mapping belongs to the interface."""

    INVALID = "invalid"
    MISSING = "missing"
    CONFLICT = "conflict"


class AllocationFailure(Exception):
    """An existing allocation rejection without an HTTP dependency."""

    def __init__(self, kind: AllocationFailureKind, detail: str) -> None:
        """Retain the failure category and unchanged diagnostic."""
        super().__init__(detail)
        self.kind = kind
        self.detail = detail


@dataclass(frozen=True)
class AllocationPlan:
    """Computed values only; nested JSON retains its existing working representation.

    This is not a deeply immutable approved or persisted snapshot. The caller owns
    snapshot copying, approval-token binding and transaction-scoped application.
    """

    allocated: float
    added: dict[str, Any]
    removed: list[dict[str, Any]]
    after: list[dict[str, Any]]
    before_total: float
    after_total: float
