"""Compatibility aliases for :mod:`openscope.shared.units`.

New consumers import the shared kernel. Existing unit values and conversion
functions retain their identities through this temporary compatibility surface.
"""

from openscope.shared.units import Unit, convert, get_unit, is_compatible

__all__ = ["Unit", "convert", "get_unit", "is_compatible"]
