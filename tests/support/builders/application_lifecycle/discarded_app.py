from pathlib import Path
from weakref import ReferenceType, ref

from fastapi.testclient import TestClient

from openscope.bootstrap import create_app
from openscope.factors.domain.registry import FactorRegistry
from openscope.infrastructure.system.settings import Settings
from openscope.interfaces.api.workspace.composition import Workspace


def discarded_app(path: Path) -> tuple[ReferenceType[Workspace], ReferenceType[FactorRegistry]]:
    """Exercise a real app and return only weak references to its heavy services."""
    app = create_app(Settings(auth_enabled=False, datasets=[], db_url=f"sqlite:///{path}"))
    service: Workspace = app.state.service
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/meta").status_code == 200
    # Release pooled connections explicitly; framework caches are a separate ownership issue.
    app.state.database.engine.dispose()
    return ref(service), ref(service.catalog.registry)
