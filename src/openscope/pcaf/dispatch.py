"""Direct routing for already validated historical v1 and explicit v2 portfolios.

No input upgrade, parsing fallback, persistence or extra application layer occurs.
"""

from openscope.pcaf.application import calculate_portfolio as current
from openscope.pcaf.legacy import v1 as legacy
from openscope.pcaf.schemas import v1, v2

__all__ = ["calculate"]


def calculate(portfolio: v2.Portfolio | v1.Portfolio) -> dict[str, object]:
    """Route the validated schema object to its original calculation implementation.

    Args:
        portfolio: Existing v1 or v2 model, never an inferred or upgraded mapping.

    Returns:
        The original version-specific mutable result mapping.

    Raises:
        TypeError: If the caller supplies neither supported validated model.
    """
    if isinstance(portfolio, v2.Portfolio):
        return current.calculate(portfolio)
    if isinstance(portfolio, v1.Portfolio):
        return legacy.calculate(portfolio)
    raise TypeError("Expected a validated PCAF v1 or v2 Portfolio")
