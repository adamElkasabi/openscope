"""Temporary middleware exports; implementation lives in interfaces.api.middleware."""

from openscope.interfaces.api.middleware.protection import APP_CSP as APP_CSP
from openscope.interfaces.api.middleware.protection import DOCS_CSP as DOCS_CSP
from openscope.interfaces.api.middleware.protection import WRITE_METHODS as WRITE_METHODS
from openscope.interfaces.api.middleware.protection import (
    SecurityHeadersMiddleware as SecurityHeadersMiddleware,
)
from openscope.interfaces.api.middleware.protection import (
    WriteRateLimitMiddleware as WriteRateLimitMiddleware,
)
