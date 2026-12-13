"""Consumer-owned batch classifier contract; provider usage/client details stay outside."""

from collections.abc import Sequence
from typing import Protocol

from openscope.classify.domain.models import Classification, LedgerLine

__all__ = ["Classifier"]


class Classifier(Protocol):
    """The one external operation consumed by the existing ledger pipeline."""

    def classify(self, lines: Sequence[LedgerLine]) -> dict[str, Classification]:
        """Return decisions keyed by requested line ID; missing decisions remain pending."""
        ...
