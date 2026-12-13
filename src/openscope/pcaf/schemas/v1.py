"""Unversioned v1 PCAF inputs, with unchanged historical validation.

These inputs are not v2 evidence-bearing snapshots and are never upgraded by
filling in dates, currencies, provenance or methodology fields.
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, GetCoreSchemaHandler, model_validator
from pydantic_core import CoreSchema

from openscope.pcaf.domain.models import AssetClass
from openscope.pcaf.schemas._compat import portfolio_reference, without_class_description

NonNegative = Annotated[float, Field(ge=0, le=1e30, allow_inf_nan=False)]


Positive = Annotated[float, Field(gt=0, le=1e30, allow_inf_nan=False)]


DENOMINATORS = {
    AssetClass.LISTED: "evic",
    AssetClass.BUSINESS: "total_equity_plus_debt",
    AssetClass.PROJECT: "project_equity_plus_debt",
    AssetClass.CRE: "property_value_at_origination",
    AssetClass.MORTGAGE: "property_value_at_origination",
    AssetClass.VEHICLE: "vehicle_value_at_origination",
    AssetClass.SOVEREIGN: "ppp_adjusted_gdp",
}


class Exposure(BaseModel):
    """Historical supplied-emissions exposure with its original denominator rules."""

    model_config = ConfigDict(extra="forbid", json_schema_extra=without_class_description)
    id: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=200)
    asset_class: AssetClass
    outstanding_amount: NonNegative
    denominator_type: str
    denominator_amount: Positive
    scope1_tco2e: NonNegative
    scope2_tco2e: NonNegative = 0
    scope3_tco2e: NonNegative | None = None
    data_quality_score: int = Field(ge=1, le=5, strict=True)
    emissions_year: int = Field(ge=1900, le=2200)
    source: str = Field(min_length=1, max_length=2000)

    @model_validator(mode="after")
    def valid_basis(self) -> "Exposure":
        """Validate the existing asset-specific denominator and capping eligibility."""
        if self.denominator_type != DENOMINATORS[self.asset_class]:
            raise ValueError(f"{self.asset_class} requires {DENOMINATORS[self.asset_class]}")
        # Property values can fall below balances. PCAF attribution is capped at 100%.
        if (
            self.asset_class not in (AssetClass.CRE, AssetClass.MORTGAGE, AssetClass.VEHICLE)
            and self.outstanding_amount > self.denominator_amount
        ):
            raise ValueError("Outstanding amount must not exceed the attribution denominator")
        return self


class Portfolio(BaseModel):
    """Historical unversioned portfolio; no implicit evidence or date upgrade."""

    model_config = ConfigDict(extra="forbid", json_schema_extra=without_class_description)
    name: str = Field(min_length=1, max_length=200)
    reporting_year: int = Field(ge=1900, le=2200)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    exposures: list[Exposure] = Field(min_length=1, max_length=10000)

    @model_validator(mode="after")
    def unique_ids(self) -> "Portfolio":
        """Reject duplicate historical exposure identifiers."""
        if len({e.id for e in self.exposures}) != len(self.exposures):
            raise ValueError("Exposure ids must be unique")
        return self

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source: type[BaseModel], handler: GetCoreSchemaHandler
    ) -> CoreSchema:
        """Keep original public schema references while using canonical Python types.

        Args:
            source: Model whose existing core schema is requested.
            handler: Pydantic schema construction callback.

        Returns:
            Original validation schema with its historical reference prefix.
        """
        return portfolio_reference(handler(source), "openscope.pcaf")


__all__ = ["AssetClass", "DENOMINATORS", "Exposure", "Portfolio", "NonNegative", "Positive"]
