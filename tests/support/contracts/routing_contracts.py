"""Accepted-12b routing, error, static and dependency contract probes, captured before 12c."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, cast

from fastapi import FastAPI, Request
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

from openscope.bootstrap import create_app as create_app
from openscope.infrastructure.system.settings import Settings
from openscope.shared.errors import OpenScopeError
from openscope.workspace.application.errors import NotFound

REQUESTS: dict[str, tuple[str, str, dict[str, Any]]] = {
    "health": ("GET", "/api/health", {}),
    "meta": ("GET", "/api/meta", {}),
    "factors": ("GET", "/api/factors?limit=2", {}),
    "factors-validation": ("GET", "/api/factors?scope=4&limit=0", {}),
    "inventories": ("GET", "/api/inventories", {}),
    "missing-inventory": ("GET", "/api/inventories/765", {}),
    "missing-inventory-lines": ("GET", "/api/inventories/765/lines", {}),
    "inventory-bad-id": ("GET", "/api/inventories/nope", {}),
    "inventory-no-file": ("POST", "/api/inventories", {"data": {"name": "Synthetic"}}),
    "csv-error": (
        "POST",
        "/api/inventories",
        {
            "files": {"file": ("synthetic.csv", b"bad\nx\n", "text/csv")},
            "data": {"name": "Synthetic"},
        },
    ),
    "classification": ("GET", "/api/classification-runs", {}),
    "missing-classification": ("GET", "/api/classification-runs/765", {}),
    "classification-bad-threshold": (
        "POST",
        "/api/classification-runs",
        {
            "files": {"file": ("synthetic.csv", b"bad\nx\n", "text/csv")},
            "data": {"name": "Synthetic", "threshold": "2"},
        },
    ),
    "disclosure-validation": ("GET", "/api/inventories/765/disclosure?grid_fossil=101", {}),
    "disclosure-missing": ("GET", "/api/inventories/765/disclosure", {}),
    "disclosure-bad-grid": (
        "GET",
        "/api/inventories/765/disclosure?grid_fossil=90&grid_nuclear=90",
        {},
    ),
    "disclosure-bad-format": ("GET", "/api/inventories/765/disclosure/export?format=pdf", {}),
    "scenario": ("GET", "/api/pathway/demo-scenario", {}),
    "pathway-validation": ("POST", "/api/inventories/765/pathway", {"json": {}}),
    "pcaf-methodology": ("GET", "/api/pcaf/methodology", {}),
    "pcaf-templates": ("GET", "/api/pcaf/templates", {}),
    "pcaf-list": ("GET", "/api/pcaf/portfolios", {}),
    "pcaf-missing": ("GET", "/api/pcaf/portfolios/765", {}),
    "pcaf-validation": ("POST", "/api/pcaf/calculate", {"json": {}}),
    "taxonomies": ("GET", "/api/xbrl/taxonomies", {}),
    "xbrl-invalid-taxonomy": (
        "GET",
        "/api/inventories/765/disclosure/tagging?taxonomy_id=synthetic",
        {},
    ),
    "suppliers": ("GET", "/api/supplier-requests", {}),
    "supplier-missing": ("GET", "/api/supplier-requests/765/history", {}),
    "supplier-validation": ("POST", "/api/supplier-requests", {"json": {}}),
    "portal-no-auth": ("GET", "/api/supplier-portal/request", {}),
    "portal-bad-auth": (
        "GET",
        "/api/supplier-portal/request",
        {"headers": {"Authorization": "Basic no"}},
    ),
    "portal-empty-token": (
        "GET",
        "/api/supplier-portal/request",
        {"headers": {"Authorization": "Bearer "}},
    ),
    "portal-missing-token": (
        "GET",
        "/api/supplier-portal/request",
        {"headers": {"Authorization": "Bearer synthetic"}},
    ),
    "identity-me": ("GET", "/api/auth/me", {}),
    "identity-logout": ("POST", "/api/auth/logout", {}),
    "identity-bad-register": ("POST", "/api/auth/register", {"json": {}}),
    "wrong-method": ("PUT", "/api/health", {}),
    "unknown-api": ("GET", "/api/does-not-exist", {}),
    "slash-redirect": ("GET", "/api/health/", {}),
    "error-not-found": ("GET", "/_contract/not-found", {}),
    "error-input": ("GET", "/_contract/input", {}),
    "error-integrity": ("GET", "/_contract/integrity", {}),
    "error-stale": ("GET", "/_contract/stale", {}),
    "spa-root": ("GET", "/", {}),
    "spa-nested": ("GET", "/nested/route", {}),
    "spa-file": ("GET", "/asset.txt", {}),
    "spa-api-guard": ("GET", "/api/unknown-static", {}),
    "spa-api-prefix": ("GET", "/api", {}),
    "spa-traversal": ("GET", "/%2e%2e/secret.txt", {}),
}
CASES = ["openapi", "route-layout", *REQUESTS]


def route_layout(app: FastAPI) -> list[dict[str, Any]]:
    """Keep registration/dependency order and transport flags, not callable owner names."""

    def dependency(node: Any) -> dict[str, Any]:
        return {
            "name": getattr(node.call, "__name__", None),
            "use_cache": node.use_cache,
            "scope": node.scope,
            "dependencies": [dependency(d) for d in node.dependencies],
        }

    def flatten(routes: Any, prefix: str = "", tags: list[str] | None = None) -> Any:
        for route in routes:
            if isinstance(route, APIRoute):
                yield route, prefix, tags or []
            elif hasattr(route, "original_router"):
                yield from flatten(
                    route.original_router.routes,
                    prefix + route.include_context.prefix,
                    [*(tags or []), *route.include_context.tags],
                )

    return [
        {
            "path": prefix + route.path,
            "name": route.name,
            "methods": sorted(route.methods or []),
            "status_code": route.status_code,
            "tags": [*tags, *route.tags],
            "description": route.description,
            "operation_id": route.unique_id,
            "include_in_schema": route.include_in_schema,
            "exclude_unset": route.response_model_exclude_unset,
            "exclude_defaults": route.response_model_exclude_defaults,
            "exclude_none": route.response_model_exclude_none,
            "by_alias": route.response_model_by_alias,
            "dependencies": dependency(route.dependant),
        }
        for route, prefix, tags in flatten(app.routes)
    ]


def probe(case: str) -> Any:
    """Run a bounded real application scenario and dispose only its own engine."""
    with TemporaryDirectory(prefix="openscope-routing-", dir="/var/tmp") as folder:
        base = Path(folder)
        static = base / "static"
        static.mkdir()
        (static / "index.html").write_text("<html>Synthetic SPA</html>")
        (static / "asset.txt").write_text("Synthetic asset")
        (base / "secret.txt").write_text("Synthetic outside secret")
        settings = Settings(
            auth_enabled=False,
            datasets=[],
            db_url=f"sqlite:///{base}/db.sqlite",
            static_dir=static if case.startswith("spa-") else None,
        )
        app = create_app(settings)
        try:
            if case == "openapi":
                return app.openapi()
            if case == "route-layout":
                return route_layout(app)
            if case.startswith("error-"):

                @app.get("/_contract/{kind}")
                def fail(kind: str, request: Request) -> None:
                    del request
                    if kind == "not-found":
                        raise NotFound("Synthetic missing")
                    if kind == "input":
                        raise OpenScopeError("Synthetic invalid")
                    if kind == "integrity":
                        raise IntegrityError("synthetic", {}, ValueError("synthetic"))
                    raise StaleDataError("synthetic")

            method, path, kwargs = REQUESTS[case]
            with TestClient(app, follow_redirects=False) as client:
                response = client.request(method, path, **kwargs)
                headers = [
                    [k.decode(), allow_methods(v.decode()) if k.decode() == "allow" else v.decode()]
                    for k, v in response.headers.raw
                    if k.decode() not in {"date", "last-modified", "etag"}
                ]
                if case == "identity-logout":
                    headers = [
                        [
                            k,
                            re.sub(r"expires=[^;]+", "expires=<date>", v)
                            if k == "set-cookie"
                            else v,
                        ]
                        for k, v in headers
                    ]
                body: Any
                try:
                    body = response.json()
                except ValueError:
                    body = {
                        "length": len(response.content),
                        "sha256": hashlib.sha256(response.content).hexdigest(),
                    }
                if case == "csv-error":
                    # Only the random tempfile basename; source location/error text remain checked.

                    body["detail"] = re.sub(r"/tmp/tmp[^ /:]+\.csv", "<upload.csv>", body["detail"])
                return {"status": response.status_code, "headers": headers, "body": body}
        finally:
            app.state.database.engine.dispose()


def allow_methods(value: str) -> str:
    """Compare written methods only: HEAD is served from GET by design, not a route method."""
    return ", ".join(sorted(m for m in value.split(", ") if m and m != "HEAD"))


def canonical_probe(case: str) -> Any:
    """Compare only JSON-compatible values; no output-field stripping or schema rewriting."""
    return cast(Any, json.loads(json.dumps(probe(case), sort_keys=True, default=str)))
