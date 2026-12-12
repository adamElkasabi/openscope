"""Stable, transport-independent error identities for shared domain failures.

Codes are additive class metadata; messages and positional exception arguments
retain their existing behavior. HTTP mappings belong to interfaces, not this kernel.
"""

from typing import ClassVar

__all__ = ["FactorError", "GWPError", "OpenScopeError", "UnitError"]


class OpenScopeError(Exception):
    """Base class for all openscope errors."""

    code: ClassVar[str] = "openscope.error"


class UnitError(OpenScopeError):
    """Raised for unknown or incompatible units."""

    code: ClassVar[str] = "units.invalid"


class FactorError(OpenScopeError):
    """Raised when an emission factor is missing, malformed or not applicable."""

    code: ClassVar[str] = "factors.invalid"


class GWPError(OpenScopeError):
    """Raised when a global warming potential is not available for a gas."""

    code: ClassVar[str] = "gwp.unavailable"
