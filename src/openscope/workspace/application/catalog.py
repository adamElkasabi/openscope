"""Existing factor-catalog filtering/ranking/pagination, independent of HTTP projections."""

from openscope.factors.domain.models import EmissionFactor


def page(
    items: list[EmissionFactor], search: str | None, scope: int | None, limit: int, offset: int
) -> tuple[int, list[EmissionFactor]]:
    """Run the existing page sequence with explicit consumed dependencies."""
    if search:
        terms = search.lower().split()
        items = [
            f
            for f in items
            if all(t in f"{f.factor_id} {f.name} {f.source}".lower() for t in terms)
        ]

        def rank(f: EmissionFactor) -> tuple[int, int, str]:
            name = f.name.lower()
            return (-sum(t in name for t in terms), len(name), f.factor_id)

        items = sorted(items, key=rank)
    if scope is not None:
        items = [f for f in items if f.scope is not None and int(f.scope) == scope]
    page = items[offset : offset + limit]
    return len(items), page
