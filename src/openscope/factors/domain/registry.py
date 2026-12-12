"""Direct in-memory factor lookup, mutation and search; no loading or serialization."""

from __future__ import annotations

from collections.abc import Iterable, Iterator

from openscope.factors.domain.edition import choose_edition, edition_key
from openscope.factors.domain.models import EmissionFactor
from openscope.shared.errors import FactorError
from openscope.shared.reporting import Scope, Scope3Category

__all__ = ["FactorRegistry"]


class FactorRegistry:
    """An in-memory, id-addressable collection of emission factors."""

    def __init__(self, factors: Iterable[EmissionFactor] = ()) -> None:
        """Index factors in input order, rejecting duplicate identifiers.

        Args:
            factors: Validated factor values supplied by the caller.

        Raises:
            FactorError: If the input contains a duplicate identifier.
        """
        self._factors: dict[str, EmissionFactor] = {}
        self._editions: dict[str, dict[int, str]] = {}  # generic id -> {year: factor id}
        for f in factors:
            self.add(f)

    def add(self, factor: EmissionFactor, *, override: bool = False) -> None:
        """Index one factor and its year-shaped identifier when present.

        Args:
            factor: Factor to index, without copying its value or provenance.
            override: Allow replacement of an existing exact identifier.

        Raises:
            FactorError: If the identifier exists and override is false.
        """
        if factor.factor_id in self._factors and not override:
            raise FactorError(f"Duplicate factor_id '{factor.factor_id}'")
        self._factors[factor.factor_id] = factor
        if edition := edition_key(factor.factor_id):
            key, year = edition
            self._editions.setdefault(key, {})[year] = factor.factor_id

    def merge(self, other: FactorRegistry) -> FactorRegistry:
        """Return a new registry where ``other``'s factors override this one's."""
        merged = FactorRegistry(self)
        for f in other:
            merged.add(f, override=True)
        return merged

    def get(self, factor_id: str) -> EmissionFactor:
        """Return a factor by exact identifier.

        Args:
            factor_id: Exact identifier; this method does not select an edition.

        Returns:
            The indexed factor object.

        Raises:
            FactorError: If the exact identifier is unknown.
        """
        try:
            return self._factors[factor_id]
        except KeyError:
            raise FactorError(f"Unknown factor_id '{factor_id}'") from None

    def resolve(self, factor_id: str, year: int | None) -> tuple[EmissionFactor, str | None]:
        """A factor by exact id, or by id without its year (the edition for ``year``).

        Returns the factor and, when an edition was chosen, a note for the audit trail. The
        edition is the one for ``year``, else the latest earlier one, else the earliest one.
        """
        if factor_id in self._factors:
            return self._factors[factor_id], None
        selected, note = choose_edition(factor_id, self._editions.get(factor_id, {}), year)
        return self._factors[selected], note

    def editions(self, factor_id: str) -> list[int]:
        """Years available for an id without its year (empty if it has none)."""
        return sorted(self._editions.get(factor_id, {}))

    def search(
        self,
        *,
        text: str | None = None,
        scope: Scope | None = None,
        scope3_category: Scope3Category | None = None,
        region: str | None = None,
    ) -> list[EmissionFactor]:
        """Filter in insertion order without inventing factor applicability.

        Args:
            text: Optional case-insensitive identifier/name substring.
            scope: Optional inventory scope filter.
            scope3_category: Optional Scope 3 category filter.
            region: Optional case-insensitive exact region filter.

        Returns:
            Matching factor objects in registry order.
        """
        out = []
        for f in self:
            if text and text.lower() not in f"{f.factor_id} {f.name}".lower():
                continue
            if scope is not None and f.scope != scope:
                continue
            if scope3_category is not None and f.scope3_category != scope3_category:
                continue
            if region and f.region.upper() != region.upper():
                continue
            out.append(f)
        return out

    def __iter__(self) -> Iterator[EmissionFactor]:
        """Iterate indexed factors in insertion order."""
        return iter(self._factors.values())

    def __len__(self) -> int:
        """Return the number of exact factor identifiers."""
        return len(self._factors)

    def __contains__(self, factor_id: object) -> bool:
        """Check exact identifier membership, not generic-edition availability."""
        return factor_id in self._factors
