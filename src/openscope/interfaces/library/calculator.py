"""Public library calculator composition with the historical bundled-factor convenience.

The pure calculator and batch values live in accounting.domain.calculator. This
small boundary alone supplies the default sample registry for the public library;
it contains no emissions, validation, batch or upstream-derivation policy.
"""

from __future__ import annotations

from openscope.accounting.domain.calculator import BatchResult as BatchResult
from openscope.accounting.domain.calculator import CalculationError as CalculationError
from openscope.accounting.domain.calculator import Calculator as _Calculator
from openscope.accounting.domain.calculator import cat3_kind as cat3_kind
from openscope.accounting.domain.ports import FactorReader
from openscope.factors import FactorRegistry
from openscope.shared.gwp import GWPSet
from openscope.shared.money import SpendNormaliser

__all__ = ["BatchResult", "CalculationError", "Calculator", "cat3_kind"]


class Calculator(_Calculator):
    """Public convenience constructor; inherits the one canonical calculator."""

    def __init__(
        self,
        registry: FactorReader | None = None,
        gwp_set: GWPSet | str = GWPSet.AR6,
        reporting_year: int | None = None,
        spend_normaliser: SpendNormaliser | None = None,
        derive_cat3: bool = False,
    ) -> None:
        """Keep the existing convenience signature, including positional arguments.

        Args:
            registry: Explicit reader, or None to load the historical sample factors.
            gwp_set: Assessment-report basis forwarded unchanged.
            reporting_year: Reporting year forwarded unchanged.
            spend_normaliser: Optional normalization configuration forwarded unchanged.
            derive_cat3: Existing upstream-derivation option forwarded unchanged.
        """
        super().__init__(
            registry if registry is not None else FactorRegistry.bundled(),
            gwp_set,
            reporting_year,
            spend_normaliser,
            derive_cat3,
        )
