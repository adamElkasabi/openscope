"""The existing seven supported PCAF asset-class identifiers."""

from enum import StrEnum

__all__ = ["AssetClass"]


class AssetClass(StrEnum):
    """An enumeration."""

    LISTED = "listed_equity_corporate_bonds"
    BUSINESS = "business_loans_unlisted_equity"
    PROJECT = "project_finance"
    CRE = "commercial_real_estate"
    MORTGAGE = "mortgages"
    VEHICLE = "motor_vehicle_loans"
    SOVEREIGN = "sovereign_debt"
