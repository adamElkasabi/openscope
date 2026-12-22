"""Shared reporting identifiers, not legal applicability or reporting-profile policy.

Enums are immutable identifiers. Their serialized values and category labels remain
stable; a reporting year alone does not select a standard or digital taxonomy.
"""

from __future__ import annotations

from enum import IntEnum, StrEnum

__all__ = ["Scope", "Scope3Category", "CalculationMethod", "Scope2Method", "EnergySource"]


class Scope(IntEnum):
    """The three corporate greenhouse-gas inventory scopes."""

    SCOPE_1 = 1
    SCOPE_2 = 2
    SCOPE_3 = 3


class Scope3Category(IntEnum):
    """The 15 categories of the GHG Protocol Corporate Value Chain (Scope 3) Standard."""

    PURCHASED_GOODS_AND_SERVICES = 1
    CAPITAL_GOODS = 2
    FUEL_AND_ENERGY_RELATED = 3
    UPSTREAM_TRANSPORTATION = 4
    WASTE = 5
    BUSINESS_TRAVEL = 6
    EMPLOYEE_COMMUTING = 7
    UPSTREAM_LEASED_ASSETS = 8
    DOWNSTREAM_TRANSPORTATION = 9
    PROCESSING_OF_SOLD_PRODUCTS = 10
    USE_OF_SOLD_PRODUCTS = 11
    END_OF_LIFE_OF_SOLD_PRODUCTS = 12
    DOWNSTREAM_LEASED_ASSETS = 13
    FRANCHISES = 14
    INVESTMENTS = 15

    @property
    def label(self) -> str:
        """Return the standard display label for this category."""
        return _SCOPE3_LABELS[self.value]


_SCOPE3_LABELS = {
    1: "Purchased goods and services",
    2: "Capital goods",
    3: "Fuel- and energy-related activities",
    4: "Upstream transportation and distribution",
    5: "Waste generated in operations",
    6: "Business travel",
    7: "Employee commuting",
    8: "Upstream leased assets",
    9: "Downstream transportation and distribution",
    10: "Processing of sold products",
    11: "Use of sold products",
    12: "End-of-life treatment of sold products",
    13: "Downstream leased assets",
    14: "Franchises",
    15: "Investments",
}


class CalculationMethod(StrEnum):
    """How the activity data was obtained, from most to least specific.

    Ordered to align with the data-quality hierarchy used in the GHG Protocol
    Scope 3 guidance and PCAF (1 = best, 5 = worst).
    """

    SUPPLIER_SPECIFIC = "supplier_specific"  # primary data from the supplier (e.g. product PCF)
    HYBRID = "hybrid"  # supplier scope 1&2 allocated + secondary data for upstream
    AVERAGE_DATA = "average_data"  # physical activity data x secondary (average) factor
    SPEND_BASED = "spend_based"  # financial data x EEIO factor
    ESTIMATED = "estimated"


class Scope2Method(StrEnum):
    """Location- and market-based approaches to Scope 2 accounting."""

    LOCATION_BASED = "location_based"
    MARKET_BASED = "market_based"


class EnergySource(StrEnum):
    """What an activity's energy is, for ESRS E1-5 energy consumption and mix."""

    FOSSIL_FUEL = "fossil_fuel"
    RENEWABLE_FUEL = "renewable_fuel"  # biofuels, biogas, biomass
    ELECTRICITY = "electricity"  # purchased grid electricity, source mix not known
    RENEWABLE_ELECTRICITY = "renewable_electricity"  # backed by energy attribute certificates
    HEAT = "heat"  # purchased heat, steam or cooling
    NON_ENERGY = "non_energy"
