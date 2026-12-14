"""Temporary aliases for canonical PCAF v2 schemas and the staged implementation."""

from openscope.infrastructure.files.pcaf_templates import templates as templates
from openscope.pcaf.application.calculate_portfolio import calculate as calculate
from openscope.pcaf.application.method_values import method_values as method_values
from openscope.pcaf.domain.coverage import coverage_matrix as coverage_matrix
from openscope.pcaf.domain.coverage import methodology_reference as methodology_reference
from openscope.pcaf.schemas.v2 import BUILDING as BUILDING
from openscope.pcaf.schemas.v2 import CORPORATE as CORPORATE
from openscope.pcaf.schemas.v2 import CURRENCIES as CURRENCIES
from openscope.pcaf.schemas.v2 import EDITION as EDITION
from openscope.pcaf.schemas.v2 import FX as FX
from openscope.pcaf.schemas.v2 import NEW_CLASSES as NEW_CLASSES
from openscope.pcaf.schemas.v2 import STANDARD_SHA256 as STANDARD_SHA256
from openscope.pcaf.schemas.v2 import STANDARD_URL as STANDARD_URL
from openscope.pcaf.schemas.v2 import Activity as Activity
from openscope.pcaf.schemas.v2 import Asset as Asset
from openscope.pcaf.schemas.v2 import AssetClass as AssetClass
from openscope.pcaf.schemas.v2 import Building as Building
from openscope.pcaf.schemas.v2 import BuildingEstimate as BuildingEstimate
from openscope.pcaf.schemas.v2 import Company as Company
from openscope.pcaf.schemas.v2 import Currency as Currency
from openscope.pcaf.schemas.v2 import Economic as Economic
from openscope.pcaf.schemas.v2 import Excluded as Excluded
from openscope.pcaf.schemas.v2 import Included as Included
from openscope.pcaf.schemas.v2 import Intensity as Intensity
from openscope.pcaf.schemas.v2 import Method as Method
from openscope.pcaf.schemas.v2 import Model as Model
from openscope.pcaf.schemas.v2 import Money as Money
from openscope.pcaf.schemas.v2 import NonNegative as NonNegative
from openscope.pcaf.schemas.v2 import Physical as Physical
from openscope.pcaf.schemas.v2 import Portfolio as Portfolio
from openscope.pcaf.schemas.v2 import Position as Position
from openscope.pcaf.schemas.v2 import Positive as Positive
from openscope.pcaf.schemas.v2 import Project as Project
from openscope.pcaf.schemas.v2 import Reported as Reported
from openscope.pcaf.schemas.v2 import Scope3 as Scope3
from openscope.pcaf.schemas.v2 import Signed as Signed
from openscope.pcaf.schemas.v2 import Sovereign as Sovereign
from openscope.pcaf.schemas.v2 import Text as Text
from openscope.pcaf.schemas.v2 import Valuation as Valuation
from openscope.pcaf.schemas.v2 import Vehicle as Vehicle
from openscope.pcaf.schemas.v2 import VehicleDistance as VehicleDistance
from openscope.pcaf.schemas.v2 import Year as Year
from openscope.pcaf.schemas.v2 import factor_years as factor_years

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
    "method_values",
    "calculate",
    "methodology_reference",
    "coverage_matrix",
    "templates",
]
