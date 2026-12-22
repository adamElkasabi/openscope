"""Explicit library loading facade for spend normalization and historical CSV APIs.

New consumers use ``shared.money`` values and ``infrastructure.files.money`` loaders.
Legacy table subclasses keep ``from_csv`` (including subclass construction) outside
the pure kernel. They remain valid inputs to the canonical normalizer/calculator.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Self

from openscope.infrastructure.files.money import load_fx_csv, load_price_index_csv
from openscope.shared.money import FXTable as _FXTable
from openscope.shared.money import PriceIndex as _PriceIndex
from openscope.shared.money import SpendNormalisationError as SpendNormalisationError
from openscope.shared.money import SpendNormaliser as _SpendNormaliser

__all__ = ["FXTable", "PriceIndex", "SpendNormalisationError", "SpendNormaliser"]


class FXTable(_FXTable):
    """Legacy rate-table subclass retaining the historical CSV classmethod."""

    @classmethod
    def from_csv(cls, path: str | Path) -> Self:
        """Load historical CSV input while preserving subclass construction.

        Args:
            path: UTF-8 CSV containing year, from, to and rate columns.

        Returns:
            An instance of the requested legacy table class.
        """
        table = cls(source=Path(path).name)
        load_fx_csv(path, into=table)
        return table


class PriceIndex(_PriceIndex):
    """Legacy price-index subclass retaining the historical CSV classmethod."""

    @classmethod
    def from_csv(cls, path: str | Path) -> Self:
        """Load historical CSV input while preserving subclass construction.

        Args:
            path: UTF-8 CSV containing currency, year and index columns.

        Returns:
            An instance of the requested legacy table class.
        """
        table = cls(source=Path(path).name)
        load_price_index_csv(path, into=table)
        return table


@dataclass
class SpendNormaliser(_SpendNormaliser):
    """Legacy normalizer whose default tables retain their CSV convenience APIs."""

    fx: FXTable = field(default_factory=FXTable)
    prices: PriceIndex = field(default_factory=PriceIndex)
