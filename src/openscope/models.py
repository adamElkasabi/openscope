"""Compatibility aliases for models now owned by their domains.

New code imports shared reporting identifiers, factor values or accounting records
from the canonical packages. These exact aliases retain public class identity,
legacy catch/type checks and historical pickle import resolution.
"""

from openscope.accounting.domain.models import ActivityRecord, EmissionResult
from openscope.factors.domain.models import EmissionFactor, FactorStatus
from openscope.shared.reporting import (
    CalculationMethod,
    EnergySource,
    Scope,
    Scope2Method,
    Scope3Category,
)

__all__ = [
    "ActivityRecord",
    "CalculationMethod",
    "EmissionFactor",
    "EmissionResult",
    "EnergySource",
    "FactorStatus",
    "Scope",
    "Scope2Method",
    "Scope3Category",
]
