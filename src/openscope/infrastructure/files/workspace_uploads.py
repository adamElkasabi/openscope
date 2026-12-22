"""Existing temporary CSV write/read/finally-cleanup mechanics; no use-case sequencing."""

import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

T = TypeVar("T")


def _save_upload(content: bytes, suffix: str = ".csv") -> Path:
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)  # noqa: SIM115
    with tmp:
        tmp.write(content)
    return Path(tmp.name)


def read_csv(content: bytes, *, save: Callable[[bytes], Path], read: Callable[[Path], T]) -> T:
    """Unlink at the original finally boundary, on successful or failed parsing."""
    path = save(content)
    try:
        return read(path)
    finally:
        path.unlink(missing_ok=True)
