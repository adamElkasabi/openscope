from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI

from openscope.bootstrap import create_app
from openscope.infrastructure.system.settings import Settings


@pytest.fixture
def app(tmp_path: Path) -> FastAPI:
    return create_app(
        Settings(
            db_url=f"sqlite:///{tmp_path}/pcaf.db",
            auth_enabled=True,
            registration_enabled=True,
            require_mfa=False,
            require_verified_email=False,
            cookie_secure=False,
        )
    )
