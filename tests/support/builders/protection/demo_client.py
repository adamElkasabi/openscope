from pathlib import Path

from fastapi.testclient import TestClient

from openscope.bootstrap import create_app
from openscope.infrastructure.system.settings import Settings
from tests.support.builders.protection.constants import EX


def demo_client(tmp_path: Path, **kw: object) -> TestClient:
    settings = Settings(
        auth_enabled=False, db_url=f"sqlite:///{tmp_path / 'p.db'}", demo_dir=EX, public_demo=True
    )
    for k, v in kw.items():
        setattr(settings, k, v)
    settings.add_demo_defaults()
    return TestClient(create_app(settings))
