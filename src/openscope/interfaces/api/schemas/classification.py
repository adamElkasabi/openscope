"""Classification HTTP request/response contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class RunOut(BaseModel):
    id: int
    name: str
    created_at: datetime
    threshold: float
    used_llm: bool
    lines: int
    by_status: dict[str, int]
    spend_by_status: dict[str, float]
    llm_usage: dict[str, Any]


class RunLineOut(BaseModel):
    line_id: str
    date: str | None
    supplier: str
    description: str
    account: str
    account_name: str
    amount: float
    currency: str
    status: str
    decision: str
    scope3_category: int | None
    factor_id: str | None
    confidence: float
    source: str
    rationale: str


class ReviewIn(BaseModel):
    reviewer: str = Field(min_length=1, max_length=200)
    action: Literal["accept", "override", "exclude"]
    scope3_category: int | None = Field(default=None, ge=1, le=15)
    factor_id: str | None = None
    note: str = Field(default="", max_length=2000)


class AuditOut(BaseModel):
    id: int
    line_id: str
    timestamp: str
    reviewer: str
    action: str
    before: dict[str, Any]
    after: dict[str, Any]
    note: str


class ExportIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    gwp_set: Literal["AR5", "AR6"] = "AR6"
    reporting_year: int | None = None


class ExportOut(BaseModel):
    inventory_id: int
    activities: int
    pending_lines: int
