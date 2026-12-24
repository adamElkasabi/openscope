"""Application-owned persistence teardown after all request lifetimes have ended."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI


@asynccontextmanager
async def application_lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Release the application database pool on shutdown, including exceptional shutdown.

    Args:
        app: Application owning its database, not a process-global engine registry.

    Yields:
        Control to the server for the complete serving lifetime.
    """
    try:
        yield
    finally:
        app.state.database.close()
