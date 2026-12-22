"""openscope — open-source, auditable carbon accounting."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from openscope.interfaces.library.calculator import Calculator as Calculator
    from openscope.interfaces.library.registry import FactorRegistry as FactorRegistry

__version__ = "0.15.0"

from openscope.accounting.domain.calculator import BatchResult  # noqa: E402
from openscope.accounting.domain.inventory import Inventory  # noqa: E402
from openscope.accounting.domain.models import ActivityRecord, EmissionResult  # noqa: E402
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


def __getattr__(name: str) -> object:
    """Load only explicitly requested public composition conveniences, never for domain imports."""
    if name == "Calculator":
        from openscope.interfaces.library.calculator import Calculator

        return Calculator
    if name == "FactorRegistry":
        from openscope.interfaces.library.registry import FactorRegistry

        return FactorRegistry
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    """Include the intentional public facade in namespace discovery."""
    return sorted(set(globals()) | set(__all__))
