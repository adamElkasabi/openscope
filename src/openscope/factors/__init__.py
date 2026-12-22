"""Factor feature package; the public loading registry is resolved only on request."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from openscope.interfaces.library.registry import FactorRegistry as FactorRegistry

__all__ = ["FactorRegistry"]


def __getattr__(name: str) -> object:
    """Keep the intentional feature facade without inward file-loading feedback."""
    if name == "FactorRegistry":
        from openscope.interfaces.library.registry import FactorRegistry

        return FactorRegistry
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
