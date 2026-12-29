"""Inventory HTTP request/response contracts."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class CategoryTotal(BaseModel):
    category: int
    label: str
    tco2e: float


class Hotspot(BaseModel):
    activity_id: str
    description: str
    scope: int
    scope3_category: int | None
    tco2e: float
    share: float


class QualityBucket(BaseModel):
    score: int
    tco2e: float
    lines: int


class MethodTotal(BaseModel):
    method: str
    tco2e: float


class LineError(BaseModel):
    activity_id: str
    message: str


class Totals(BaseModel):
    scope1_tco2e: float
    scope2_location_tco2e: float
    scope2_market_tco2e: float
    scope2_market_fallback_sites: list[str]
    scope3_tco2e: float
    scope3_by_category: list[CategoryTotal]
    total_tco2e: float
    data_quality_score: float | None
    illustrative_factor_share: float
    line_items: int


class Analytics(BaseModel):
    totals: Totals
    hotspots: list[Hotspot]
    data_quality: list[QualityBucket]
    by_method: list[MethodTotal]
    errors: list[LineError]


class InventoryOut(BaseModel):
    id: int
    name: str
    created_at: datetime
    source: str
    gwp_set: str
    reporting_year: int | None
    created_by: str = ""
    total_tco2e: float
    line_items: int
    error_count: int


class InventoryDetail(InventoryOut):
    analytics: Analytics


class LineOut(BaseModel):
    activity_id: str
    derived_from: str | None = None  # Scope 1/2 activity a derived Category 3 line comes from
    description: str
    site: str | None
    supplier: str | None
    scope: int
    scope3_category: int | None
    scope2_method: str | None
    method: str
    quantity: float
    unit: str
    factor_id: str
    factor_source: str
    factor_status: str
    gwp_set: str
    co2e_kg: float
    data_quality_score: int
    trace: list[str]
    evidence: dict[str, str] | None = None


class RecalculationIn(BaseModel):
    """Input for re-running one stored inventory under the current factor registry."""

    reason: str = Field(min_length=1, max_length=500)
    name: str | None = Field(default=None, min_length=1, max_length=200)


class RecalculationOut(BaseModel):
    """The re-run inventory and what moved against the inventory it replaces."""

    inventory: InventoryDetail
    previous_inventory_id: int
    delta_tco2e: float
    changed_lines: int
