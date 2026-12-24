from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from openscope.bootstrap import create_app
from openscope.infrastructure.system.settings import Settings
from tests.support.builders.api.constants import EX


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    settings = Settings(auth_enabled=False, db_url=f"sqlite:///{tmp_path / 'test.db'}", demo_dir=EX)
    settings.add_demo_defaults()
    return TestClient(create_app(settings))
