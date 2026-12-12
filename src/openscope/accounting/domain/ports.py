"""The calculator's narrow factor-access contract; no persistence or loading facade.

One real injection seam permits in-memory/fake readers without requiring registry
mutation, search, iteration, CSV methods, database objects or framework types.
"""

from typing import Protocol

from openscope.factors.domain.models import EmissionFactor

__all__ = ["FactorReader"]


class FactorReader(Protocol):
    """Read only the factor information consumed by inventory calculation."""

    def get(self, factor_id: str) -> EmissionFactor:
        """Return an exact factor or raise FactorError when it is unavailable."""
        ...

    def resolve(self, factor_id: str, year: int | None) -> tuple[EmissionFactor, str | None]:
        """Return an exact/edition-selected factor and any audit-trail note."""
        ...

    def __contains__(self, factor_id: object) -> bool:
        """Report whether an exact identifier is present for upstream derivation."""
        ...
