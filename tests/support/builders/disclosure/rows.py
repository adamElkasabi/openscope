from __future__ import annotations

from openscope.reporting.domain.models import Disclosure, Row


def rows(d: Disclosure) -> dict[str, Row]:
    return {r.key: r for r in d.rows}
