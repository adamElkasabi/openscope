"""Transport-independent workspace lookup failures, with historical diagnostics."""

from openscope.shared.errors import OpenScopeError


class NotFound(OpenScopeError):
    """The existing tenant-visible workspace object could not be found."""


class Conflict(OpenScopeError):
    """The existing workspace state refuses the requested change."""
