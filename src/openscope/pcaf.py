"""PCAF Part A attribution for seven asset classes, using supplied emissions.

No proxy factor database, automatic quality assessment, avoided emissions, removals,
securitisations or facilitated emissions. Monetary inputs must share currency/date.
Reference: https://carbonaccountingfinancials.com/standard
"""

from enum import StrEnum
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

NonNegative = Annotated[float, Field(ge=0, le=1e30, allow_inf_nan=False)]
Positive = Annotated[float, Field(gt=0, le=1e30, allow_inf_nan=False)]


class AssetClass(StrEnum):
    LISTED = "listed_equity_corporate_bonds"
    BUSINESS = "business_loans_unlisted_equity"
    PROJECT = "project_finance"
    CRE = "commercial_real_estate"
    MORTGAGE = "mortgages"
    VEHICLE = "motor_vehicle_loans"
    SOVEREIGN = "sovereign_debt"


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
    model_config = ConfigDict(extra="forbid")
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
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200)
    reporting_year: int = Field(ge=1900, le=2200)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    exposures: list[Exposure] = Field(min_length=1, max_length=10000)

    @model_validator(mode="after")
    def unique_ids(self) -> "Portfolio":
        if len({e.id for e in self.exposures}) != len(self.exposures):
            raise ValueError("Exposure ids must be unique")
        return self


def calculate(portfolio: Portfolio) -> dict[str, Any]:
    lines: list[dict[str, Any]] = []
    for e in portfolio.exposures:
        ratio = min(e.outstanding_amount / e.denominator_amount, 1.0)
        warnings = []
        if e.scope3_tco2e is None:
            warnings.append("Scope 3 missing; not treated as measured zero")
        if e.emissions_year != portfolio.reporting_year:
            warnings.append("Emissions year differs from reporting year")
        if e.asset_class == AssetClass.SOVEREIGN:
            warnings.append(
                "Supply production-based sovereign emissions excluding LULUCF; "
                "consumption-based and LULUCF disclosures are not included"
            )
        lines.append(
            {
                "id": e.id,
                "name": e.name,
                "asset_class": e.asset_class.value,
                "attribution_factor": ratio,
                "financed_scope1_tco2e": ratio * e.scope1_tco2e,
                "financed_scope2_tco2e": ratio * e.scope2_tco2e,
                "financed_scope3_tco2e": (
                    ratio * e.scope3_tco2e if e.scope3_tco2e is not None else None
                ),
                "data_quality_score": e.data_quality_score,
                "warnings": warnings,
                "trace": [
                    f"{e.outstanding_amount} {portfolio.currency} / "
                    f"{e.denominator_type} {e.denominator_amount} = {ratio:.12g} (cap 1)",
                    "Financed emissions = attribution factor × supplied tCO2e",
                    f"Source: {e.source}; emissions year: {e.emissions_year}",
                ],
            }
        )
    outstanding = sum(e.outstanding_amount for e in portfolio.exposures)
    totals = {
        f"financed_scope{s}_tco2e": sum(line[f"financed_scope{s}_tco2e"] or 0 for line in lines)
        for s in (1, 2, 3)
    }
    return {
        "name": portfolio.name,
        "reporting_year": portfolio.reporting_year,
        "currency": portfolio.currency,
        "outstanding_amount": outstanding,
        **totals,
        "total_financed_tco2e": sum(totals.values()),
        "scope3_coverage": sum(
            e.outstanding_amount for e in portfolio.exposures if e.scope3_tco2e is not None
        )
        / outstanding
        if outstanding
        else None,
        "weighted_data_quality_score": sum(
            e.outstanding_amount * e.data_quality_score for e in portfolio.exposures
        )
        / outstanding
        if outstanding
        else None,
        "lines": lines,
        "schema_version": 1,
        "calculation_complete": False,
        "filing_compliant": False,
        "migration_required": (
            "Legacy arithmetic only; supply dates, currencies, evidence and methods in schema v2."
        ),
        "basis": "LEGACY (unversioned): PCAF attribution; supplied emissions "
        "and user-assessed quality. "
        "Scope 3 totals cover supplied values only. Not a certification.",
    }
