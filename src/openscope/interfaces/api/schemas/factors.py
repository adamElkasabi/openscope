"""Factors HTTP request/response contracts."""

from __future__ import annotations

from pydantic import BaseModel


class FactorOut(BaseModel):
    factor_id: str
    name: str
    activity_unit: str
    co2e_kg: float | None
    gases: dict[str, float]
    gwp_basis: str | None
    scope: int | None
    scope3_category: int | None
    scope2_method: str | None
    region: str
    year: int | None
    source: str
    source_url: str | None
    status: str
    notes: str | None


class FactorPage(BaseModel):
    total: int
    items: list[FactorOut]
