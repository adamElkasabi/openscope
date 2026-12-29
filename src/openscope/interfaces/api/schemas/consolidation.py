"""Entity registry and group consolidation HTTP contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class EntityIn(BaseModel):
    """Input for registering one reporting entity."""

    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    kind: Literal["legal_entity", "site"] = "legal_entity"
    parent_code: str | None = Field(default=None, max_length=64)
    active_from_year: int | None = None
    active_to_year: int | None = None


class EntityOut(BaseModel):
    """A registered reporting entity."""

    id: int
    code: str
    name: str
    kind: str
    parent_code: str | None
    active_from_year: int | None
    active_to_year: int | None
    created_by: str
    created_at: datetime


class SiteTotalOut(BaseModel):
    """One site's contribution to a consolidated year."""

    site: str
    entity_code: str
    tco2e: float
    lines: int


class DuplicateOut(BaseModel):
    """An activity filed in more than one inventory of the same year."""

    activity_id: str
    inventory_ids: list[int]
    tco2e: float


class EliminationOut(BaseModel):
    """An activity bought from another registered entity of the same group."""

    activity_id: str
    supplier: str
    counterparty_code: str
    entity_code: str | None
    tco2e: float
    scope: int


class EntityTotalOut(BaseModel):
    """One entity's own tonnage and the tonnage of its whole subtree."""

    code: str
    own_tco2e: float
    subtree_tco2e: float


class ConsolidationOut(BaseModel):
    """One year's group roll-up, including what could not be rolled up."""

    year: int
    total_tco2e: float
    by_scope: dict[str, float]
    by_entity: dict[str, float]
    sites: list[SiteTotalOut]
    unmapped_sites: list[str]
    unmapped_tco2e: float
    duplicates: list[DuplicateOut]
    duplicate_tco2e: float
    eliminations: list[EliminationOut]
    eliminated_tco2e: float
    group_tco2e: float
    hierarchy: list[EntityTotalOut]
    inventory_ids: list[int]
