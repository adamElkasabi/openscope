"""Existing indented JSON encoding with ISO date values and standard encoder failure behavior."""

from __future__ import annotations

import json
from datetime import date

__all__ = ["dumps_json"]


def _json_default(o: object) -> str:
    if isinstance(o, date):
        return o.isoformat()
    raise TypeError(type(o))


def dumps_json(obj: object) -> str:
    """Retain indentation, escaping, date conversion and standard JSON encoder semantics."""
    return json.dumps(obj, indent=2, default=_json_default)
