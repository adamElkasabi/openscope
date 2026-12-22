"""Validated caller inputs; payload dictionaries retain existing JSON shapes, not DTO imports."""

from dataclasses import dataclass
from datetime import date
from typing import Any


@dataclass(frozen=True)
class Invite:
    """Existing validated request invitation fields."""

    supplier: str
    email: str
    reporting_year: int
    expires_in_days: int
    delivery: str


@dataclass(frozen=True)
class Delivery:
    """Existing validated delivery rotation fields."""

    expires_in_days: int
    delivery: str


@dataclass(frozen=True)
class Review:
    """Existing review decision and displayed revision/version stamps."""

    decision: str
    note: str
    submission_id: int | None
    expected_version: int | None


@dataclass(frozen=True)
class Submission:
    """Validated submission payload plus the date/evidence values used by orchestration."""

    payload: dict[str, Any]
    period_start: date | None
    period_end: date | None
    evidence_ids: list[str]


@dataclass(frozen=True)
class Allocation:
    """Already validated allocation input, without the API model or approval token."""

    inventory_id: int
    payload: dict[str, Any]


@dataclass(frozen=True)
class Reverse:
    """Existing reversal input; an approved historical snapshot is never edited."""

    inventory_id: int
    incorporation_event_id: int
    reason: str
