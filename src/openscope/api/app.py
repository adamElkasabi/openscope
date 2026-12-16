"""Temporary ASGI factory/import entry; delete at Step13 after entry-point migration."""

from openscope.bootstrap import create_app as create_app
from openscope.infrastructure.system.settings import Settings as Settings
from openscope.interfaces.api.dependencies import DEMO_MAX_UPLOAD_BYTES as DEMO_MAX_UPLOAD_BYTES
from openscope.interfaces.api.dependencies import MAX_UPLOAD_BYTES as MAX_UPLOAD_BYTES
from openscope.interfaces.api.middleware.authentication import AuthMiddleware as AuthMiddleware
from openscope.interfaces.api.middleware.evidence import EvidenceBodyLimit as EvidenceBodyLimit


def __getattr__(name: str) -> object:
    """Retain the lazy historical uvicorn entry until mandatory Step13 deletion."""
    if name == "app":
        return create_app()
    raise AttributeError(name)
