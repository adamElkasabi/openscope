"""Direct yearly identifier and edition-selection policy, independent of data loading."""

from __future__ import annotations

import re
from collections.abc import Mapping

from openscope.shared.errors import FactorError

__all__ = ["choose_edition", "edition_key", "generic_id"]

_YEARLY_ID = re.compile(r"^([A-Za-z][A-Za-z0-9]*)-((?:19|20)\d\d)-(.+)$")


def generic_id(factor_id: str) -> str:
    """The factor id without its dataset year: DESNZ-2025-1_100_1004_6 -> DESNZ-1_100_1004_6."""
    m = _YEARLY_ID.match(factor_id)
    return f"{m.group(1)}-{m.group(3)}" if m else factor_id


def edition_key(factor_id: str) -> tuple[str, int] | None:
    """Extract a generic key and year only from a year-shaped dataset identifier.

    Args:
        factor_id: Exact identifier; version numbers such as 1.3 are not years.

    Returns:
        Generic identifier and dataset year, or None for a non-yearly identifier.
    """
    m = _YEARLY_ID.match(factor_id)
    return (f"{m.group(1)}-{m.group(3)}", int(m.group(2))) if m else None


def choose_edition(
    factor_id: str, editions: Mapping[int, str], year: int | None
) -> tuple[str, str]:
    """Select matching, latest-earlier, earliest or undated-latest edition.

    Args:
        factor_id: Generic identifier used in audit messages.
        editions: Available years mapped to exact factor identifiers.
        year: Activity year, or None if unknown.

    Returns:
        Exact factor identifier and the unchanged audit-trail note.

    Raises:
        FactorError: If no editions exist for the identifier.
    """
    if not editions:
        raise FactorError(f"Unknown factor_id '{factor_id}'")
    years = sorted(editions)
    if year is None:
        chosen = years[-1]
        note = f"Edition: {chosen} (latest; the activity has no year)"
    elif year in editions:
        chosen = year
        note = f"Edition: {chosen}, matching the activity year"
    elif earlier := [y for y in years if y < year]:
        chosen = earlier[-1]
        note = f"WARNING: no {year} edition of {factor_id}; using {chosen}, the latest earlier one"
    else:
        chosen = years[0]
        note = (
            f"WARNING: no {year} or earlier edition of {factor_id}; using {chosen}, "
            "the earliest available"
        )
    return editions[chosen], note
