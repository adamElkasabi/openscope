"""Compatibility supplier-memory loading conveniences; matching has one canonical owner."""

from __future__ import annotations

from pathlib import Path

from openscope.classify.domain.memory import MemoryEntry as MemoryEntry
from openscope.classify.domain.memory import SupplierMemory as _SupplierMemory
from openscope.classify.domain.memory import normalise_supplier as normalise_supplier

__all__ = ["MemoryEntry", "SupplierMemory", "normalise_supplier"]


class SupplierMemory(_SupplierMemory):
    """Historical persistence-capable memory; inherits all in-memory policy."""

    @classmethod
    def load(cls, path: str | Path) -> SupplierMemory:
        """Load JSON through the file adapter, retaining the requested class."""
        from openscope.infrastructure.files.classification_memory import load_supplier_memory

        return cls(load_supplier_memory(path).entries)

    def save(self, path: str | Path) -> None:
        """Save JSON through the file adapter without changing memory."""
        from openscope.infrastructure.files.classification_memory import save_supplier_memory

        save_supplier_memory(self, path)
