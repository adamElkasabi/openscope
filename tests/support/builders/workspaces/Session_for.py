from __future__ import annotations

from fastapi import FastAPI
from sqlalchemy.orm import Session


def Session_for(app: FastAPI) -> Session:
    # Test-only maintenance access.
    from sqlalchemy.orm import Session

    return Session(app.state.database.engine)
