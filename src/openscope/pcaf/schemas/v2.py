"""Evidence-bearing PCAF v2 inputs with unchanged existing validation controls.

Method coverage, dates, currencies, valuations and evidence requirements retain
exactly the original contracts. This schema is not a full-standard compliance claim.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    GetCoreSchemaHandler,
    StringConstraints,
    model_validator,
)
from pydantic_core import CoreSchema

from openscope.pcaf.domain.models import AssetClass
from openscope.pcaf.schemas._compat import portfolio_reference, without_class_description

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


NonNegative = Annotated[float, Field(ge=0, le=1e30, allow_inf_nan=False)]


Positive = Annotated[float, Field(ge=1e-12, le=1e30, allow_inf_nan=False)]


Signed = Annotated[float, Field(ge=-1e30, le=1e30, allow_inf_nan=False)]


Year = Annotated[int, Field(ge=1900, le=2200, strict=True)]


Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]


STANDARD_URL = (
    "https://carbonaccountingfinancials.com/files/standard-launch-2025/"
    "PCAF-PartA-2025-V3-15012026.pdf"
)


STANDARD_SHA256 = "7c2b6b9725df9723e2837a42faf96cb5af8d821a7936b401d6ca58fbcc394a2c"


EDITION = "PCAF-PartA-2025-third-edition-2026-01-15"


CURRENCIES = set(
    [
        "AED",
        "AFN",
        "ALL",
        "AMD",
        "AOA",
        "ARS",
        "AUD",
        "AWG",
        "AZN",
        "BAM",
        "BBD",
        "BDT",
        "BGN",
        "BHD",
        "BIF",
        "BMD",
        "BND",
        "BOB",
        "BOV",
        "BRL",
        "BSD",
        "BTN",
        "BWP",
        "BYN",
        "BZD",
        "CAD",
        "CDF",
        "CHE",
        "CHF",
        "CHW",
        "CLF",
        "CLP",
        "CNY",
        "COP",
        "COU",
        "CRC",
        "CUP",
        "CVE",
        "CZK",
        "DJF",
        "DKK",
        "DOP",
        "DZD",
        "EGP",
        "ERN",
        "ETB",
        "EUR",
        "FJD",
        "FKP",
        "GBP",
        "GEL",
        "GHS",
        "GIP",
        "GMD",
        "GNF",
        "GTQ",
        "GYD",
        "HKD",
        "HNL",
        "HTG",
        "HUF",
        "IDR",
        "ILS",
        "INR",
        "IQD",
        "IRR",
        "ISK",
        "JMD",
        "JOD",
        "JPY",
        "KES",
        "KGS",
        "KHR",
        "KMF",
        "KPW",
        "KRW",
        "KWD",
        "KYD",
        "KZT",
        "LAK",
        "LBP",
        "LKR",
        "LRD",
        "LSL",
        "LYD",
        "MAD",
        "MDL",
        "MGA",
        "MKD",
        "MMK",
        "MNT",
        "MOP",
        "MRU",
        "MUR",
        "MVR",
        "MWK",
        "MXN",
        "MXV",
        "MYR",
        "MZN",
        "NAD",
        "NGN",
        "NIO",
        "NOK",
        "NPR",
        "NZD",
        "OMR",
        "PAB",
        "PEN",
        "PGK",
        "PHP",
        "PKR",
        "PLN",
        "PYG",
        "QAR",
        "RON",
        "RSD",
        "RUB",
        "RWF",
        "SAR",
        "SBD",
        "SCR",
        "SDG",
        "SEK",
        "SGD",
        "SHP",
        "SLE",
        "SOS",
        "SRD",
        "SSP",
        "STN",
        "SVC",
        "SYP",
        "SZL",
        "THB",
        "TJS",
        "TMT",
        "TND",
        "TOP",
        "TRY",
        "TTD",
        "TWD",
        "TZS",
        "UAH",
        "UGX",
        "USD",
        "UYI",
        "UYU",
        "UYW",
        "UZS",
        "VED",
        "VES",
        "VND",
        "VUV",
        "WST",
        "XAF",
        "XCD",
        "XCG",
        "XOF",
        "XPF",
        "YER",
        "ZAR",
        "ZMW",
        "ZWG",
    ]
)


NEW_CLASSES = {"use_of_proceeds", "securitizations_structured_products", "sub_sovereign_debt"}


CORPORATE = {AssetClass.LISTED, AssetClass.BUSINESS, AssetClass.PROJECT}


BUILDING = {AssetClass.CRE, AssetClass.MORTGAGE}


class Model(BaseModel):
    """Common existing forbid-extra contract for v2 input values."""

    model_config = ConfigDict(extra="forbid", json_schema_extra=without_class_description)


class Money(Model):
    """Explicit dated financial amount, currency and evidence source."""

    amount: NonNegative
    currency: Currency
    as_of: date
    source: Text

    @model_validator(mode="after")
    def currency_known(self) -> Money:
        """Reject an unsupported currency in this explicit input."""
        if self.currency not in CURRENCIES:
            raise ValueError("Unsupported ISO 4217 currency")
        return self


class FX(Model):
    """Dated sourced portfolio-currency conversion rate."""

    currency: Currency
    portfolio_currency_per_unit: Annotated[float, Field(ge=1e-12, le=1e12, allow_inf_nan=False)]
    as_of: date
    source: Text


class Valuation(Model):
    """Asset-specific dated denominator components and explicit fallback evidence."""

    basis: Literal[
        "evic",
        "total_equity_plus_debt",
        "project_equity_plus_debt",
        "total_assets",
        "project_value_at_origination",
        "property_value_at_origination",
        "latest_property_value_frozen",
        "vehicle_value_at_origination",
        "ppp_adjusted_gdp",
    ]
    currency: Currency
    as_of: date
    source: Text
    amount: Positive | None = None
    equity: Signed | None = None
    debt: NonNegative | None = None
    common_market_cap: NonNegative | None = None
    preferred_market_cap: NonNegative | None = None
    minority_interest: NonNegative | None = None
    fallback_reason: Text | None = None
    first_accounting_date: date | None = None

    @model_validator(mode="after")
    def components(self) -> Valuation:
        """Validate the original denominator components and fallback evidence."""
        if self.currency not in CURRENCIES:
            raise ValueError("Unsupported valuation currency")
        parts = {"equity", "debt", "common_market_cap", "preferred_market_cap", "minority_interest"}
        if self.basis == "evic":
            required = {"debt", "common_market_cap", "preferred_market_cap", "minority_interest"}
        elif self.basis in {"total_equity_plus_debt", "project_equity_plus_debt"}:
            required = {"equity", "debt"}
        else:
            required = set()
        if required:
            if self.amount is not None or any(getattr(self, k) is None for k in required):
                raise ValueError("Supply explicit valuation components, not a parallel total")
        elif self.amount is None:
            raise ValueError("This valuation basis requires a positive amount")
        if any(getattr(self, k) is not None for k in parts - required):
            raise ValueError("Valuation contains components not applicable to its basis")
        if self.value() < 1e-12:
            raise ValueError("Attribution denominator must be positive after equity adjustment")
        fallback = self.basis in {
            "total_assets",
            "project_value_at_origination",
            "latest_property_value_frozen",
        }
        if fallback != (self.fallback_reason is not None):
            raise ValueError("Fallback reason is required only for fallback valuation bases")
        if self.basis == "latest_property_value_frozen":
            if self.first_accounting_date is None or self.as_of > self.first_accounting_date:
                raise ValueError("Frozen property value needs its original first accounting date")
        elif self.first_accounting_date is not None:
            raise ValueError("First accounting date applies only to frozen property fallback")
        return self

    def value(self) -> float:
        """Return the original denominator value, including negative-equity adjustment."""
        if self.basis == "evic":
            return sum(
                getattr(self, k) or 0
                for k in ("common_market_cap", "preferred_market_cap", "debt", "minority_interest")
            )
        if self.basis in {"total_equity_plus_debt", "project_equity_plus_debt"}:
            return max(self.equity or 0, 0) + (self.debt or 0)
        return self.amount or 0


class Company(Model):
    """Company identity, country, sector, listing and instrument inputs."""

    kind: Literal["company"]
    country: Annotated[str, StringConstraints(pattern=r"^[A-Z]{2}$")]
    sector: Text
    instrument: Literal["listed_equity", "corporate_bond", "business_loan", "unlisted_equity"]
    listed: bool


class Project(Model):
    """Project-specific identity, country and sector inputs."""

    kind: Literal["project"]
    country: Annotated[str, StringConstraints(pattern=r"^[A-Z]{2}$")]
    sector: Text
    project_id: Text


class Building(Model):
    """Building identity, area and sourced energy-label inputs."""

    kind: Literal["building"]
    country: Annotated[str, StringConstraints(pattern=r"^[A-Z]{2}$")]
    property_type: Text
    property_id: Text
    floor_area_m2: Positive | None = None
    energy_label: Text | None = None
    energy_label_source: Text | None = None


class Vehicle(Model):
    """Vehicle identity and applicable type or make/model inputs."""

    kind: Literal["vehicle"]
    country: Annotated[str, StringConstraints(pattern=r"^[A-Z]{2}$")]
    vehicle_id: Text
    vehicle_type: Text | None = None
    make_model: Text | None = None


class Sovereign(Model):
    """Territorial sovereign boundary and separately sourced supplementary figures."""

    kind: Literal["sovereign"]
    country: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
    boundary: Literal["territorial_production_excluding_lulucf"]
    gdp_year: Year
    lulucf_net_tco2e: Signed | None = None
    lulucf_source: Text | None = None
    consumption_tco2e: NonNegative | None = None
    consumption_source: Text | None = None

    @model_validator(mode="after")
    def sources(self) -> Sovereign:
        """Require a separate source for each supplementary sovereign figure."""
        for field in ("lulucf", "consumption"):
            value = self.lulucf_net_tco2e if field == "lulucf" else self.consumption_tco2e
            if (value is not None) != (getattr(self, f"{field}_source") is not None):
                raise ValueError("Supplementary sovereign figures require their own sources")
        return self


Asset = Annotated[Company | Project | Building | Vehicle | Sovereign, Field(discriminator="kind")]


class Reported(Model):
    """Reported emissions with explicit assurance status and reference."""

    method: Literal["reported"]
    scope1_tco2e: NonNegative
    scope2_tco2e: NonNegative
    verified: bool
    source: Text
    verification_reference: Text | None = None

    @model_validator(mode="after")
    def assurance(self) -> Reported:
        """Validate the existing assurance flag/reference pairing."""
        if self.verified != (self.verification_reference is not None):
            raise ValueError("Verified emissions require an assurance reference")
        return self


class Activity(Model):
    """Sourced physical activity and unit-matched emission factor."""

    scope: Literal[1, 2]
    quantity: NonNegative
    unit: Literal["kWh", "litre", "kg", "tonne", "m3", "unit", "passenger_km", "tonne_km"]
    factor_kgco2e_per_unit: NonNegative
    factor_unit: Literal["kWh", "litre", "kg", "tonne", "m3", "unit", "passenger_km", "tonne_km"]
    factor_year: Year
    factor_source: Text
    activity_source: Text
    geography: Text

    @model_validator(mode="after")
    def units_match(self) -> Activity:
        """Reject mismatched activity and factor units without conversion."""
        if self.unit != self.factor_unit:
            raise ValueError("Activity and factor units must match; no silent unit conversion")
        return self


class Physical(Model):
    """Existing physical-method activities and explicit process boundary."""

    method: Literal["physical_energy", "physical_production", "building_energy", "vehicle_fuel"]
    activities: list[Activity] = Field(min_length=1, max_length=200)
    boundary_note: Text
    # Explicit zero is an attestation that there are no additional process emissions.
    process_scope1_tco2e: NonNegative
    supplier_specific: bool = False

    @model_validator(mode="after")
    def applicable_units(self) -> Physical:
        """Validate the original physical-method units and process boundaries."""
        if self.method in {"physical_energy", "building_energy"} and any(
            a.unit not in {"kWh", "litre", "kg", "m3"} for a in self.activities
        ):
            raise ValueError("Energy method requires energy/fuel quantities")
        if self.method == "vehicle_fuel" and any(
            a.unit not in {"kWh", "litre", "kg", "m3"} for a in self.activities
        ):
            raise ValueError("Vehicle fuel method requires fuel or electricity quantities")
        if self.method not in {"building_energy"} and self.supplier_specific:
            raise ValueError("Supplier-specific scoring switch only applies to buildings")
        if self.method in {"building_energy", "vehicle_fuel"} and self.process_scope1_tco2e != 0:
            raise ValueError("Operational building/vehicle methods do not add process emissions")
        return self


class Intensity(Model):
    """Sourced country/sector/currency-specific economic emission intensity."""

    scope1_tco2e_per_unit: NonNegative
    scope2_tco2e_per_unit: NonNegative
    currency: Currency
    factor_year: Year
    geography: Text
    sector: Text
    source: Text

    @model_validator(mode="after")
    def currency_known(self) -> Intensity:
        """Reject an unsupported currency in this explicit input."""
        if self.currency not in CURRENCIES:
            raise ValueError("Unsupported intensity currency")
        return self


class Economic(Model):
    """Existing revenue, asset or turnover estimation inputs."""

    method: Literal["economic_revenue", "economic_assets", "economic_turnover"]
    intensity: Intensity
    revenue: Money | None = None
    asset_turnover: Positive | None = None
    turnover_source: Text | None = None
    boundary_note: Text

    @model_validator(mode="after")
    def inputs(self) -> Economic:
        """Validate the original revenue/turnover input combination."""
        if (self.method == "economic_revenue") != (self.revenue is not None):
            raise ValueError("Revenue is required only for the revenue method")
        if self.method == "economic_turnover":
            if self.asset_turnover is None or self.turnover_source is None:
                raise ValueError("Turnover method requires a sourced annual turnover ratio")
        elif self.asset_turnover is not None or self.turnover_source is not None:
            raise ValueError("Turnover inputs are not applicable to this method")
        return self


class BuildingEstimate(Model):
    """Sourced building energy statistics and factors for the declared method."""

    method: Literal["building_energy_label", "building_statistical_area", "building_average"]
    # kWh/m²/year for area methods; kWh/building/year for average method.
    annual_energy: Positive
    energy_source: Text
    factor_scope1_kgco2e_per_kwh: NonNegative
    factor_scope2_kgco2e_per_kwh: NonNegative
    factor_source: Text
    factor_year: Year
    geography: Text
    property_type: Text


class VehicleDistance(Model):
    """Sourced distance and efficiency inputs, preserving fuel/electricity units."""

    method: Literal["vehicle_distance"]
    annual_distance_km: NonNegative
    distance_basis: Literal["actual", "local_statistics", "regional_statistics"]
    distance_source: Text
    efficiency_basis: Literal["make_model", "vehicle_type", "average_vehicle"]
    # Supports hybrid vehicles without merging fuel and electricity units.
    fuel_litres_per_100km: NonNegative
    electricity_kwh_per_100km: NonNegative
    fuel_factor_kgco2e_per_litre: NonNegative
    electricity_factor_kgco2e_per_kwh: NonNegative
    efficiency_source: Text
    factor_source: Text
    factor_year: Year
    geography: Text

    @model_validator(mode="after")
    def score_basis(self) -> VehicleDistance:
        """Validate existing vehicle distance and efficiency evidence compatibility."""
        if self.efficiency_basis != "make_model" and self.distance_basis == "actual":
            raise ValueError("Vehicle-unspecific methods require statistical distance data")
        return self


Method = Annotated[
    Reported | Physical | Economic | BuildingEstimate | VehicleDistance,
    Field(discriminator="method"),
]


class Scope3(Model):
    """Optional sourced reported or revenue-estimated Scope 3 inputs."""

    method: Literal["reported", "economic_revenue"]
    source: Text
    tco2e: NonNegative | None = None
    verified: bool = False
    verification_reference: Text | None = None
    revenue: Money | None = None
    tco2e_per_currency: NonNegative | None = None
    factor_currency: Currency | None = None
    factor_year: Year | None = None
    sector: Text | None = None
    geography: Text | None = None

    @model_validator(mode="after")
    def fields_for_method(self) -> Scope3:
        """Validate the existing reported versus economic Scope 3 fields."""
        economic_fields = (
            self.revenue,
            self.tco2e_per_currency,
            self.factor_currency,
            self.factor_year,
            self.sector,
            self.geography,
        )
        if self.method == "reported":
            if self.tco2e is None or any(v is not None for v in economic_fields):
                raise ValueError("Reported Scope 3 needs tCO2e, not estimation inputs")
            if self.verified != (self.verification_reference is not None):
                raise ValueError("Verified Scope 3 requires its own assurance reference")
        else:
            if any(v is None for v in economic_fields) or self.tco2e is not None:
                raise ValueError("Economic Scope 3 needs revenue and sourced sector factors")
            if self.verified or self.verification_reference is not None:
                raise ValueError("Estimated Scope 3 cannot be marked verified")
            if self.factor_currency not in CURRENCIES:
                raise ValueError("Unsupported Scope 3 factor currency")
        return self


class Included(Model):
    """Included position with existing asset/method/date/valuation compatibility checks."""

    status: Literal["included"]
    id: Text
    name: Text
    asset_class: AssetClass
    outstanding: Money
    origination_date: date
    valuation: Valuation | None
    missing_valuation_reason: Text | None = None
    asset: Asset
    emissions_year: Year
    emissions_period_start: date
    emissions_period_end: date
    emissions: Method
    scope3: Scope3 | None = None

    @model_validator(mode="after")
    def methodology(self) -> Included:
        """Validate the original asset-specific inputs and method compatibility."""
        a, m, v = self.asset, self.emissions, self.valuation
        period_days = (self.emissions_period_end - self.emissions_period_start).days + 1
        if period_days not in (365, 366) or self.emissions_period_end.year != self.emissions_year:
            raise ValueError("Supply an annual emissions period ending in emissions_year")
        expected_kind = (
            "company"
            if self.asset_class in {AssetClass.LISTED, AssetClass.BUSINESS}
            else "project"
            if self.asset_class == AssetClass.PROJECT
            else "building"
            if self.asset_class in BUILDING
            else "vehicle"
            if self.asset_class == AssetClass.VEHICLE
            else "sovereign"
        )
        if a.kind != expected_kind:
            raise ValueError("Asset-specific inputs do not match the asset class")
        if self.origination_date > self.outstanding.as_of:
            raise ValueError("Origination cannot follow the exposure date")
        direct = isinstance(m, Economic) and m.method != "economic_revenue"
        unknown_vehicle = self.asset_class == AssetClass.VEHICLE and v is None
        if v is None:
            if not (direct or unknown_vehicle) or self.missing_valuation_reason is None:
                raise ValueError("Missing valuation requires an applicable method and explanation")
        elif self.missing_valuation_reason is not None or direct:
            raise ValueError("Direct asset/turnover estimation requires a missing denominator")
        if isinstance(a, Company):
            if self.asset_class == AssetClass.LISTED:
                if a.instrument not in {"listed_equity", "corporate_bond"}:
                    raise ValueError("Listed asset class requires equity or corporate bond")
            elif a.instrument not in {"business_loan", "unlisted_equity"}:
                raise ValueError("Business asset class requires a loan or unlisted equity")
            if (a.instrument == "listed_equity" and not a.listed) or (
                a.instrument == "unlisted_equity" and a.listed
            ):
                raise ValueError("Instrument and listing status conflict")
        if v:
            if v.as_of > self.outstanding.as_of:
                raise ValueError("Valuation cannot be future-dated")
            if isinstance(a, Company):
                allowed = {"evic"} if a.listed else {"total_equity_plus_debt", "total_assets"}
            elif isinstance(a, Project):
                allowed = {
                    "project_equity_plus_debt",
                    "total_assets",
                    "project_value_at_origination",
                }
            elif isinstance(a, Building):
                allowed = {"property_value_at_origination", "latest_property_value_frozen"}
            elif isinstance(a, Vehicle):
                allowed = {"vehicle_value_at_origination"}
            else:
                allowed = {"ppp_adjusted_gdp"}
            if v.basis not in allowed:
                raise ValueError(f"Asset requires valuation basis in {sorted(allowed)}")
            if v.basis.endswith("at_origination") and v.as_of != self.origination_date:
                raise ValueError("Origination valuation must retain its actual origination date")
            if v.first_accounting_date and v.first_accounting_date > self.outstanding.as_of:
                raise ValueError("First accounting date cannot be after reporting")
        if self.asset_class in CORPORATE:
            assert isinstance(a, (Company, Project))
            if isinstance(m, Economic) and (
                m.intensity.sector != a.sector or m.intensity.geography != a.country
            ):
                raise ValueError("Economic factors must match asset sector and country")
            if not isinstance(m, (Reported, Physical, Economic)) or (
                isinstance(m, Physical)
                and m.method not in {"physical_energy", "physical_production"}
            ):
                raise ValueError("Unsupported corporate/project emissions method")
        elif isinstance(a, Building):
            if not isinstance(m, BuildingEstimate) and not (
                isinstance(m, Physical) and m.method == "building_energy"
            ):
                raise ValueError("Buildings require actual energy or area/average estimation")
            if isinstance(m, BuildingEstimate):
                if m.method != "building_average" and a.floor_area_m2 is None:
                    raise ValueError("Area estimation requires measured floor area")
                if m.method == "building_energy_label" and (
                    a.energy_label is None or a.energy_label_source is None
                ):
                    raise ValueError("Label estimation requires an official sourced energy label")
                if m.geography != a.country or m.property_type != a.property_type:
                    raise ValueError("Building statistics must match country and property type")
        elif isinstance(a, Vehicle):
            if not isinstance(m, VehicleDistance) and not (
                isinstance(m, Physical) and m.method == "vehicle_fuel"
            ):
                raise ValueError("Vehicles require actual fuel or distance/efficiency data")
            if isinstance(m, VehicleDistance):
                if m.efficiency_basis == "make_model" and a.make_model is None:
                    raise ValueError("Make/model efficiency requires make/model identification")
                if m.efficiency_basis == "vehicle_type" and a.vehicle_type is None:
                    raise ValueError("Type efficiency requires vehicle type")
                if m.geography != a.country:
                    raise ValueError("Vehicle statistics must match the asset country")
        else:
            assert isinstance(a, Sovereign)
            if not isinstance(m, Reported):
                raise ValueError("Only reported territorial sovereign emissions supported")
            if v is None or v.currency != "USD" or v.as_of.year != a.gdp_year:
                raise ValueError(
                    "PPP GDP must be sourced international USD for the stated GDP year"
                )
        if isinstance(a, Sovereign) and self.scope3 and self.scope3.method != "reported":
            raise ValueError(
                "Sovereign imported Scope 3 must be reported, not corporate revenue proxy"
            )
        if (
            self.scope3
            and isinstance(a, (Company, Project))
            and self.scope3.method == "economic_revenue"
            and (self.scope3.sector != a.sector or self.scope3.geography != a.country)
        ):
            raise ValueError("Scope 3 economic factors must match asset sector and country")
        if self.scope3 and direct:
            raise ValueError(
                "Scope 3 needs a known denominator; direct proxy Scope 3 is unsupported"
            )
        if self.scope3 and isinstance(a, (Building, Vehicle)):
            raise ValueError("Optional embodied/construction emissions are not supported here")
        return self


class Excluded(Model):
    """Explicit excluded balance, asset class and reason in the financial perimeter."""

    status: Literal["excluded"]
    id: Text
    name: Text
    asset_class: Literal[
        "listed_equity_corporate_bonds",
        "business_loans_unlisted_equity",
        "project_finance",
        "commercial_real_estate",
        "mortgages",
        "motor_vehicle_loans",
        "sovereign_debt",
        "use_of_proceeds",
        "securitizations_structured_products",
        "sub_sovereign_debt",
    ]
    outstanding: Money
    reason: Text


Position = Annotated[Included | Excluded, Field(discriminator="status")]


class Portfolio(Model):
    """Explicit v2 financial perimeter, methodology edition and currency/date controls."""

    schema_version: Literal[2]
    standard_edition: Literal["PCAF-PartA-2025-third-edition-2026-01-15"]
    name: Text
    reporting_date: date
    currency: Currency
    fx_rates: list[FX] = Field(default_factory=list, max_length=200)
    exposures: list[Position] = Field(min_length=1, max_length=10000)
    # Explicit reconciliation to the full financial perimeter; not merely the included rows.
    total_portfolio_outstanding: NonNegative
    consolidation: Literal["operational_control", "financial_control"]
    boundary_description: Text
    base_year_recalculation_policy: Text
    significance_threshold_percent: Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]

    @model_validator(mode="after")
    def controls(self) -> Portfolio:
        """Validate the original perimeter, dates, factors, currencies and reconciliation."""
        if self.currency not in CURRENCIES:
            raise ValueError("Unsupported portfolio currency")
        if len({e.id for e in self.exposures}) != len(self.exposures):
            raise ValueError("Exposure ids must be unique, including excluded positions")
        if len({f.currency for f in self.fx_rates}) != len(self.fx_rates):
            raise ValueError("Duplicate FX currency")
        if any(
            f.currency not in CURRENCIES
            or f.currency == self.currency
            or f.as_of != self.reporting_date
            for f in self.fx_rates
        ):
            raise ValueError("FX requires recognized non-base currency and exact reporting date")
        currencies: set[str] = set()
        for e in self.exposures:
            if e.outstanding.as_of != self.reporting_date:
                raise ValueError("All positions must have the exact portfolio reporting date")
            currencies.add(e.outstanding.currency)
            if isinstance(e, Included):
                if e.emissions_period_end > self.reporting_date:
                    raise ValueError("Emissions period cannot end after reporting date")
                if e.emissions_year > self.reporting_date.year:
                    raise ValueError("Future emissions year is not allowed")
                if e.valuation:
                    currencies.add(e.valuation.currency)
                if isinstance(e.emissions, Economic):
                    m = e.emissions
                    currencies.add(m.intensity.currency)
                    if m.revenue:
                        if (
                            m.revenue.as_of.year != e.emissions_year
                            or m.revenue.as_of > self.reporting_date
                        ):
                            raise ValueError("Revenue must correspond to the emissions year")
                        currencies.add(m.revenue.currency)
                if e.scope3 and e.scope3.method == "economic_revenue":
                    assert e.scope3.revenue is not None and e.scope3.factor_currency is not None
                    if (
                        e.scope3.revenue.as_of.year != e.emissions_year
                        or e.scope3.revenue.as_of > self.reporting_date
                    ):
                        raise ValueError("Scope 3 revenue must correspond to emissions year")
                    currencies.update({e.scope3.revenue.currency, e.scope3.factor_currency})
                years = factor_years(e)
                if any(y > self.reporting_date.year for y in years):
                    raise ValueError("Future factor year is not allowed")
        supplied = {f.currency for f in self.fx_rates}
        if currencies - {self.currency} != supplied:
            raise ValueError("Supply exactly one sourced FX rate for every used non-base currency")
        total = sum(
            e.outstanding.amount * self.rate(e.outstanding.currency) for e in self.exposures
        )
        if abs(total - self.total_portfolio_outstanding) > max(0.01, abs(total) * 1e-12):
            raise ValueError("Included + excluded outstanding must reconcile to the full portfolio")
        return self

    def rate(self, currency: str) -> float:
        """Return an explicitly supplied conversion rate, or one for base currency.

        Args:
            currency: Input currency whose portfolio rate is required.

        Returns:
            Portfolio currency per unit of input currency.

        Raises:
            ValueError: If no explicit required rate exists.
        """
        if currency == self.currency:
            return 1.0
        for f in self.fx_rates:
            if f.currency == currency:
                return f.portfolio_currency_per_unit
        raise ValueError(f"Missing FX for {currency}")

    def converted(self, money: Money, currency: str) -> float:
        """Convert the existing amount using explicit portfolio snapshot rates.

        Args:
            money: Dated sourced financial amount.
            currency: Requested target currency.

        Returns:
            Original cross-rate conversion result.
        """
        return money.amount * self.rate(money.currency) / self.rate(currency)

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
        return portfolio_reference(handler(source), "openscope.pcaf_v2")


def factor_years(e: Included) -> list[int]:
    """Collect the original factor-year inputs used by portfolio validation.

    Args:
        e: Included exposure with an explicit existing method.

    Returns:
        Supplied factor years without inference or lookup.
    """
    m = e.emissions
    years = (
        [a.factor_year for a in m.activities]
        if isinstance(m, Physical)
        else [m.intensity.factor_year]
        if isinstance(m, Economic)
        else [m.factor_year]
        if isinstance(m, (BuildingEstimate, VehicleDistance))
        else []
    )
    if e.scope3 and e.scope3.factor_year:
        years.append(e.scope3.factor_year)
    return years


__all__ = [
    "Text",
    "NonNegative",
    "Positive",
    "Signed",
    "Year",
    "Currency",
    "STANDARD_URL",
    "STANDARD_SHA256",
    "EDITION",
    "CURRENCIES",
    "NEW_CLASSES",
    "CORPORATE",
    "BUILDING",
    "Model",
    "Money",
    "FX",
    "Valuation",
    "Company",
    "Project",
    "Building",
    "Vehicle",
    "Sovereign",
    "Asset",
    "Reported",
    "Activity",
    "Physical",
    "Intensity",
    "Economic",
    "BuildingEstimate",
    "VehicleDistance",
    "Method",
    "Scope3",
    "Included",
    "Excluded",
    "Position",
    "Portfolio",
    "AssetClass",
    "factor_years",
]
