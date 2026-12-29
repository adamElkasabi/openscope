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
    methodology_version: str
    created_at: datetime


class RestatementOut(BaseModel):
    """A recorded replacement of an inventory inside a closed year."""

    year: int
    original_inventory_id: int | None
    replacement_inventory_id: int
    reason: str
    actor: str
    trigger: str
    methodology_version: str
    created_at: datetime


class PeriodsOut(BaseModel):
    """Every closure and restatement the tenant has on record."""

    locks: list[PeriodLockOut]
    restatements: list[RestatementOut]


class BundleLineOut(BaseModel):
    """One figure in an assurance bundle, with the factor record it was computed from."""

    activity_id: str
    scope: int
    co2e_kg: float
    factor_id: str
    factor_source: str
    evidence: dict[str, str] | None = None


class BundleInventoryOut(BaseModel):
    """One inventory inside an assurance bundle."""

    id: int
    name: str
    source: str
    gwp_set: str
    created_by: str
    created_at: datetime
    total_tco2e: float
    lines: list[BundleLineOut]


class AssuranceBundleOut(BaseModel):
    """Everything an assurance provider needs for one reporting year.

    ``sha256`` digests the bundle content without ``generated_at``, so two downloads of the
    same closed year produce the same digest and a changed digest means changed evidence.
    """

    year: int
    locked: bool
    lock: PeriodLockOut | None
    restatements: list[RestatementOut]
    inventories: list[BundleInventoryOut]
    methodology_version: str
    generated_at: datetime
    sha256: str
