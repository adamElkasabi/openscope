"""Supplier memory: decisions a reviewer confirmed, reused for future lines.

Most ledgers are dominated by a long tail of repeat suppliers. Once a reviewer has
confirmed how a supplier's spend should be treated, the same supplier is classified from
memory, with no model call and the reviewer named in the rationale.
"""

from __future__ import annotations

import re

from pydantic import BaseModel

from openscope.classify.domain.models import Classification, Decision, LedgerLine, Source
from openscope.shared.reporting import Scope3Category

_SUFFIXES = re.compile(
    r"\b(ltd|limited|llc|inc|incorporated|plc|gmbh|ag|sa|sas|bv|nv|co|corp|corporation|llp)\b\.?"
)


def normalise_supplier(name: str) -> str:
    """Return the historical ASCII key after suffix/punctuation removal."""
    s = name.lower()
    s = _SUFFIXES.sub(" ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


__all__ = ["MemoryEntry", "SupplierMemory", "normalise_supplier"]


class MemoryEntry(BaseModel):
    """Mutable reviewer-confirmed supplier decision and audit attribution."""

    decision: Decision
    scope3_category: Scope3Category | None = None
    factor_id: str | None = None
    reviewer: str
    reviewed_at: str


class SupplierMemory:
    """In-memory normalized supplier decisions; no persistence or inference."""

    def __init__(self, entries: dict[str, MemoryEntry] | None = None) -> None:
        """Copy entry keys while retaining original mutable entry references."""
        self.entries = dict(entries or {})

    def __len__(self) -> int:
        """Return the stored normalized-key count."""
        return len(self.entries)

    def lookup(self, line: LedgerLine) -> Classification | None:
        """Return a fresh historical-confidence decision for a known nonempty key."""
        key = normalise_supplier(line.supplier)
        if not key or (e := self.entries.get(key)) is None:
            return None
        return Classification(
            decision=e.decision,
            scope3_category=e.scope3_category,
            factor_id=e.factor_id,
            confidence=0.95,
            source=Source.MEMORY,
            rationale=f"supplier previously reviewed by {e.reviewer} ({e.reviewed_at[:10]})",
        )

    def remember(self, supplier: str, entry: MemoryEntry) -> None:
        """Replace a normalized supplier entry, ignoring an empty normalized name."""
        key = normalise_supplier(supplier)
        if key:
            self.entries[key] = entry
