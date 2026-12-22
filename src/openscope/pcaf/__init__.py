"""Historical PCAF library facade; explicit versioned contracts live in schemas.

The existing default Portfolio/Exposure/calculate remain v1 for compatibility.
Version-aware consumers use schemas.v1/v2 and dispatch.calculate explicitly.
"""

from openscope.pcaf.domain.models import AssetClass as AssetClass
from openscope.pcaf.legacy.v1 import calculate as calculate
from openscope.pcaf.schemas.v1 import DENOMINATORS as DENOMINATORS
from openscope.pcaf.schemas.v1 import Exposure as Exposure
from openscope.pcaf.schemas.v1 import NonNegative as NonNegative
from openscope.pcaf.schemas.v1 import Portfolio as Portfolio
from openscope.pcaf.schemas.v1 import Positive as Positive

__all__ = ["AssetClass", "DENOMINATORS", "Exposure", "Portfolio", "calculate"]
