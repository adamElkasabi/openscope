"""Reporting-period closure and restatement HTTP contracts."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class PeriodLockIn(BaseModel):
    """Input for closing one reporting year."""

    note: str = Field(default="", max_length=500)


class PeriodLockOut(BaseModel):
    """A closed reporting year and the operator who closed it."""

    year: int
    actor: str
    note: str
    created_at: datetime


class RestatementOut(BaseModel):
    """A recorded replacement of an inventory inside a closed year."""

    year: int
    original_inventory_id: int | None
    replacement_inventory_id: int
    reason: str
    actor: str
    created_at: datetime


class PeriodsOut(BaseModel):
    """Every closure and restatement the tenant has on record."""

    locks: list[PeriodLockOut]
    restatements: list[RestatementOut]
