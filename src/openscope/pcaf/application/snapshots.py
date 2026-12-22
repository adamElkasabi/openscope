"""Existing PCAF calculation and immutable-save workflows, independent of HTTP/ORM."""

from typing import Any

from openscope.pcaf.application.ports import SnapshotStore
from openscope.pcaf.dispatch import calculate as calculate_portfolio
from openscope.pcaf.schemas import v1, v2


def calculate_snapshot(body: v2.Portfolio | v1.Portfolio, store: SnapshotStore) -> dict[str, Any]:
    """Check saved v2 baselines without reserving and calculate the supplied version."""
    if isinstance(body, v2.Portfolio):
        store.check_frozen_valuations(body, reserve=False)
    return calculate_portfolio(body)


def save_snapshot(body: v2.Portfolio | v1.Portfolio, store: SnapshotStore) -> dict[str, Any]:
    """Reserve, normalize, recheck, calculate and commit in the original operation order.

    The second non-reserving check is intentional existing behavior. The store's
    session owns rollback on any exception; no premature commit or retry is added.
    Historical v1 remains explicitly historical and does not reserve v2 baselines.
    """
    if isinstance(body, v2.Portfolio):
        store.check_frozen_valuations(body, reserve=True)
    return store.save_snapshot(body.model_dump(mode="json"), calculate_snapshot(body, store))


def list_snapshots(store: SnapshotStore) -> list[dict[str, Any]]:
    """List existing immutable snapshots without recalculation or legacy upgrading."""
    return store.list_snapshots()


def get_snapshot(portfolio_id: int, store: SnapshotStore) -> dict[str, Any] | None:
    """Read an existing visible snapshot; leave HTTP not-found translation to transport."""
    return store.get_snapshot(portfolio_id)
