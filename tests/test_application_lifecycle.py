"""Application-factory retention and cache-eviction integration regressions."""

from pathlib import Path
from weakref import ReferenceType, ref

from fastapi.testclient import TestClient
from support_resources import release_application_test_resources

from openscope.bootstrap import create_app as create_app
from openscope.factors.domain.registry import FactorRegistry
from openscope.infrastructure.system.settings import Settings as Settings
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


def test_discarded_factories_release_services_and_factors(tmp_path: Path) -> None:
    references = [discarded_app(tmp_path / f"app-{i}.db") for i in range(3)]
    release_application_test_resources()
    assert all(service() is None and registry() is None for service, registry in references)


def test_eviction_preserves_live_application_behavior(tmp_path: Path) -> None:
    app = create_app(
        Settings(auth_enabled=False, datasets=[], db_url=f"sqlite:///{tmp_path / 'live.db'}")
    )
    with TestClient(app) as client:
        before = client.get("/api/meta")
        assert before.status_code == 200
        service: Workspace = app.state.service
        registry = service.catalog.registry
        release_application_test_resources()
        after = client.get("/api/meta")
        assert after.status_code == 200 and after.json() == before.json()
        assert app.state.service is service and service.catalog.registry is registry
    app.state.database.engine.dispose()
