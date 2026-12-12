"""Compatibility imports; new callers use :mod:`openscope.shared.errors`.

Retained while downstream consumers migrate. These aliases preserve exception
identity, so existing catch clauses continue to handle shared-kernel errors.
"""

from openscope.shared.errors import FactorError, GWPError, OpenScopeError, UnitError

__all__ = ["FactorError", "GWPError", "OpenScopeError", "UnitError"]
