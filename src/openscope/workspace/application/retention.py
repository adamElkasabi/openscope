"""Public-demo retention/name policy sequence, not HTTP or database ownership."""

from openscope.shared.errors import OpenScopeError
from openscope.workspace.application.ports import RetentionConfiguration, RetentionStore


def prune(store: RetentionStore, *, configuration: RetentionConfiguration) -> None:
    """Public demo: keep only the newest visitor uploads (demo data is never removed)."""
    if not configuration.public_demo:
        return
    keep = configuration.demo_max_uploads
    visitor_inventories = store.visitor_inventories(keep)
    visitor_runs = store.visitor_runs(keep)
    for row in [*visitor_inventories, *visitor_runs]:
        store.delete(row)
    if visitor_inventories or visitor_runs:
        store.commit()


def check_name(name: str, *, public_demo: bool) -> None:
    """Ledger runs are protected by their name prefix, so visitors cannot reuse it.

    (Inventories are protected by ``source == "demo"``, so their names are not restricted.)
    """
    if public_demo and name.strip().lower().startswith("demo:"):
        raise OpenScopeError("Names starting with 'Demo:' are reserved in the public demo")
