"""Temporary compatibility facade for the historical loading-capable registry.

Pure lookup lives in factors.domain.registry; loading and writing live in explicit
adapters. Keep the old convenience API while callers migrate, not a second policy.
"""

from __future__ import annotations

from pathlib import Path
from typing import Self

from openscope.factors.domain.edition import generic_id as generic_id
from openscope.factors.domain.registry import FactorRegistry as _Registry
from openscope.infrastructure.datasets.factors import (
    available_factor_datasets,
    load_bundled_factors,
    load_factor_dataset,
)
from openscope.infrastructure.files.factors import (
    CSV_COLUMNS as CSV_COLUMNS,
)
from openscope.infrastructure.files.factors import (
    read_factor_rows,
    write_factor_csv,
)

__all__ = ["CSV_COLUMNS", "FactorRegistry", "generic_id"]


class FactorRegistry(_Registry):
    """Historical registry subclass retaining CSV and bundled-file conveniences."""

    @classmethod
    def from_csv(cls, path: str | Path) -> Self:
        """Load a factor CSV using the explicit file adapter.

        Args:
            path: Source CSV path.

        Returns:
            A loading-capable registry of the requested class.
        """
        path = Path(path)
        with path.open(newline="", encoding="utf-8") as fh:
            return cls(cls._read(fh, str(path)))

    @classmethod
    def bundled(cls) -> Self:
        """Return a loading-capable registry of the historical sample factors."""
        return cls(load_bundled_factors())

    @classmethod
    def dataset(cls, name: str) -> Self:
        """Load an exact dataset or all editions of a yearless catalog name.

        Args:
            name: Case-insensitive dataset name or yearless prefix.

        Returns:
            A loading-capable registry of the requested class.
        """
        return cls(load_factor_dataset(name))

    available_datasets = staticmethod(available_factor_datasets)
    _read = staticmethod(read_factor_rows)

    def merge(self, other: _Registry) -> FactorRegistry:
        """Return a new legacy registry with the other registry overriding conflicts.

        Args:
            other: Registry whose factors take precedence on identifier conflicts.

        Returns:
            A new loading-capable registry, without changing either input.
        """
        return FactorRegistry(super().merge(other))

    def to_csv(self, path: str | Path, header_comment: str | None = None) -> None:
        """Write the registry through the explicit CSV adapter.

        Args:
            path: Destination CSV path.
            header_comment: Optional text emitted as comment lines.
        """
        write_factor_csv(self, path, header_comment)
