"""The demonstrated snapshot operations consumed by PCAF application workflows."""

from typing import Any, Protocol

from openscope.pcaf.schemas import v2


class FrozenValuationConflict(ValueError):
    """An existing saved property baseline conflicts with the supplied valuation."""


class SnapshotStore(Protocol):
    """A caller-scoped store retaining existing tenant and transaction boundaries."""

    def check_frozen_valuations(self, body: v2.Portfolio, *, reserve: bool) -> None:
        """Check or reserve original property baselines within the caller transaction."""
        ...

    def save_snapshot(self, data: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
        """Add and commit the immutable snapshot together with any baseline reservations."""
        ...

    def list_snapshots(self) -> list[dict[str, Any]]:
        """Return visible snapshots in existing descending ID order."""
        ...

    def get_snapshot(self, portfolio_id: int) -> dict[str, Any] | None:
        """Return a visible snapshot or None, never infer another tenant's visibility."""
        ...
