"""Supplier allocation HTTP input contracts."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=2000)]


class Allocation(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    inventory_id: int = Field(gt=0)
    submission_id: int = Field(gt=0)
    category: Literal[1, 2]
    allocation_share: float = Field(gt=0, le=1)
    allocation_basis: Text
    goods_boundary: Text
    period_start: date
    period_end: date
    scope2_basis: Literal["location_based", "market_based"]
    include_supplier_scope3: bool = False
    upstream_boundary_note: Text
    replace_activity_ids: list[str] = Field(default_factory=list, max_length=10000)
    approval_note: Text


class Apply(Allocation):
    preview_token: str = Field(pattern=r"^[a-f0-9]{64}$")


class Reverse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    inventory_id: int = Field(gt=0)
    incorporation_event_id: int = Field(gt=0)
    reason: Text
