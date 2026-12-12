"""Supplier-memory JSON persistence, preserving missing-file and byte formatting behavior."""

from __future__ import annotations

import json
from pathlib import Path

from openscope.classify.domain.memory import MemoryEntry, SupplierMemory

__all__ = ["load_supplier_memory", "save_supplier_memory"]


def load_supplier_memory(path: str | Path) -> SupplierMemory:
    """Read recorded entries, or return empty memory if the path does not exist.

    Args:
        path: Existing optional UTF-8 JSON memory file.

    Returns:
        Canonical mutable memory retaining stored keys without renormalizing them.
    """
    p = Path(path)
    if not p.exists():
        return SupplierMemory()
    raw = json.loads(p.read_text(encoding="utf-8"))
    return SupplierMemory({k: MemoryEntry.model_validate(v) for k, v in raw.items()})


def save_supplier_memory(memory: SupplierMemory, path: str | Path) -> None:
    """Write sorted entries using historical indented JSON and trailing newline.

    Args:
        memory: Explicit entries to serialize; no locking or atomicity is implied.
        path: Destination UTF-8 JSON path.
    """
    data = {k: v.model_dump(mode="json") for k, v in sorted(memory.entries.items())}
    Path(path).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
