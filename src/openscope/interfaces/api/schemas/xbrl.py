"""Xbrl HTTP input contracts."""

from pydantic import BaseModel, ConfigDict, Field

from openscope.reporting.domain import xbrl_catalog


class XbrlOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    taxonomy_id: str = Field(default=xbrl_catalog.TAXONOMY_ID, max_length=100)
    entity_identifier: str = Field(default="", max_length=200)
    entity_scheme: str = Field(default="https://standards.iso.org/iso/17442", max_length=500)
    prior_id: int | None = Field(default=None, gt=0)
    base_id: int | None = Field(default=None, gt=0)
    net_revenue: float | None = Field(default=None, gt=0)
    revenue_currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    ets_share: float | None = Field(default=None, ge=0, le=1)
