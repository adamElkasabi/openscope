"""Supplier engagement HTTP input contracts."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from openscope.suppliers.domain.evidence_policy import FILE_COUNT_LIMIT

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Number = Annotated[float, Field(ge=0, le=1e30, allow_inf_nan=False)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SupplierInvite(Model):
    supplier: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    reporting_year: int = Field(ge=1900, le=2200)
    expires_in_days: int = Field(default=30, ge=1, le=90)
    delivery: Literal["manual", "email"] = "manual"


class Delivery(Model):
    expires_in_days: int = Field(default=30, ge=1, le=90)
    delivery: Literal["manual", "email"]


class SupplierSubmission(Model):
    scope1_tco2e: Number
    scope2_location_tco2e: Number
    scope2_market_tco2e: Number | None = None
    scope3_tco2e: Number | None = None
    methodology: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=10, max_length=5000)
    ]
    evidence_url: str | None = Field(default=None, max_length=2000, pattern=r"^https://[^\s]+$")
    evidence_ids: list[str] = Field(default_factory=list, max_length=FILE_COUNT_LIMIT)
    contact_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
    ]
    assured: bool = False
    reported_gwp_set: Literal["AR5", "AR6"] | None = None
    period_start: date | None = None
    period_end: date | None = None
    boundary_description: Text | None = None

    @model_validator(mode="after")
    def explicit_period(self) -> "SupplierSubmission":
        """Retain paired-period, boundary and duplicate-evidence checks in original order."""
        if (self.period_start is None) != (self.period_end is None):
            raise ValueError("Supply both period start and end")
        if self.period_start and self.boundary_description is None:
            raise ValueError("An explicit period requires an organizational/operational boundary")
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("Duplicate evidence IDs")
        return self


class SupplierReview(Model):
    decision: Literal["accepted", "changes_requested"]
    note: Text
    submission_id: int | None = Field(default=None, gt=0)
    expected_version: int | None = Field(default=None, gt=0)
