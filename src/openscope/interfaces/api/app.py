"""Native ASGI factory/entry; environment construction remains lazy until explicitly requested."""

from openscope.bootstrap import create_app as create_app


def __getattr__(name: str) -> object:
    """Build the ASGI app only for the explicit lazy app attribute."""
    if name == "app":
        return create_app()
    raise AttributeError(name)
