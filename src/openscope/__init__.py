"""openscope — open-source, auditable carbon accounting."""

__version__ = "0.15.0"

from openscope.accounting.domain.calculator import BatchResult  # noqa: E402
from openscope.accounting.domain.inventory import Inventory  # noqa: E402
from openscope.accounting.domain.models import ActivityRecord, EmissionResult  # noqa: E402
from openscope.engine import Calculator  # noqa: E402
from openscope.factors import FactorRegistry  # noqa: E402
from openscope.factors.domain.models import EmissionFactor, FactorStatus  # noqa: E402
from openscope.shared.gwp import GWPSet  # noqa: E402
from openscope.shared.reporting import CalculationMethod, Scope, Scope2Method, Scope3Category  # noqa: E402

__all__ = [
    "ActivityRecord",
    "BatchResult",
    "CalculationMethod",
    "Calculator",
    "EmissionFactor",
    "EmissionResult",
    "FactorRegistry",
    "FactorStatus",
    "GWPSet",
    "Inventory",
    "Scope",
    "Scope2Method",
    "Scope3Category",
    "__version__",
]
