from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI

from openscope.bootstrap import create_app
from openscope.infrastructure.system.settings import Settings
from tests.support.builders.workspaces.constants import EX


@pytest.fixture
def app(tmp_path: Path) -> FastAPI:
    settings = Settings(
        db_url=f"sqlite:///{tmp_path / 'auth.db'}",
        auth_enabled=True,
        registration_enabled=True,
        require_mfa=False,
        require_verified_email=False,
        cookie_secure=False,
        demo_dir=EX,
    )
    settings.add_demo_defaults()
    return create_app(settings)
