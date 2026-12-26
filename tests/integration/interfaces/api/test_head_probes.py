"""HEAD probes answer with the GET status and headers and never a body."""

import base64
import os
from pathlib import Path

from fastapi.testclient import TestClient

from openscope.bootstrap import create_app
from openscope.infrastructure.system.settings import Settings


def _static_dir(tmp_path: Path) -> Path:
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text("<app-root></app-root>", encoding="utf-8")
    return static


def test_head_health_and_meta_match_get_without_a_body(tmp_path: Path) -> None:
    app = create_app(Settings(auth_enabled=False, db_url=f"sqlite:///{tmp_path / 'h.db'}"))
    with TestClient(app) as client:
        for path in ("/api/health", "/api/meta"):
            get = client.get(path)
            head = client.head(path)
            assert head.status_code == get.status_code == 200
            assert head.content == b""
            assert head.headers["content-type"] == get.headers["content-type"]
            assert head.headers["content-security-policy"] == get.headers["content-security-policy"]
            if "content-length" in get.headers:
                assert head.headers["content-length"] == get.headers["content-length"]


def test_head_on_the_served_dashboard_root_matches_get(tmp_path: Path) -> None:
    app = create_app(
        Settings(
            auth_enabled=False,
            static_dir=_static_dir(tmp_path),
            db_url=f"sqlite:///{tmp_path / 's.db'}",
        )
    )
    with TestClient(app) as client:
        get = client.get("/")
        head = client.head("/")
        assert head.status_code == get.status_code == 200
        assert head.content == b""
        assert head.headers["content-type"] == get.headers["content-type"]


def test_head_keeps_authentication_and_routing_semantics(tmp_path: Path) -> None:
    settings = Settings(
        auth_enabled=True,
        security_key=base64.b64encode(os.urandom(32)).decode(),
        db_url=f"sqlite:///{tmp_path / 'a.db'}",
    )
    with TestClient(create_app(settings)) as client:
        protected = client.head("/api/inventories")
        assert protected.status_code == 401
        assert protected.content == b""
        assert client.head("/api/health").status_code == 200
        # HEAD is answered from GET, so an unknown API path matches GET there too.
        unknown = client.get("/api/not-a-route").status_code
        assert client.head("/api/not-a-route").status_code == unknown
        # Unauthenticated mode resolves the route first: HEAD matches GET here too.
        assert client.head("/api/demo").status_code == client.get("/api/demo").status_code


def test_head_reports_not_found_for_unknown_api_paths_when_open(tmp_path: Path) -> None:
    app = create_app(Settings(auth_enabled=False, db_url=f"sqlite:///{tmp_path / 'o.db'}"))
    with TestClient(app) as client:
        assert client.head("/api/not-a-route").status_code == 404
        # A POST-only endpoint still reports method not allowed.
        assert client.head("/api/demo").status_code == 405 == client.get("/api/demo").status_code
