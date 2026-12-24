from __future__ import annotations

from typing import TypedDict

from tests.support.contracts.types import JsonObject


class ReferenceCase(TypedDict):
    """The existing reference-file envelope; portfolio values remain mutation-friendly."""

    id: str
    portfolio: JsonObject
    expected: JsonObject
