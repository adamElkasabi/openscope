"""Exact pre-7d aggregation, template and stateful snapshot HTTP contracts."""

import gzip
import json
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from openscope.bootstrap import create_app as create_app
from openscope.infrastructure.files.pcaf_templates import templates
from openscope.infrastructure.system.settings import Settings as Settings
from openscope.pcaf.application import calculate_portfolio as _v2__calculate_portfolio
from openscope.pcaf.dispatch import calculate
from openscope.pcaf.domain.coverage import coverage_matrix
from openscope.pcaf.schemas import v2

_VERSION = f"3.{min(sys.version_info.minor, 13)}"
_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (
            Path(__file__).parent / f"fixtures/pcaf-orchestration-before-{_VERSION}.json.gz"
        ).read_bytes()
    )
)


@pytest.mark.parametrize("case", _BASELINE["aggregates"], ids=lambda case: str(case["name"]))
def test_original_mixed_portfolio_aggregation_and_serialization(case: dict[str, Any]) -> None:
    portfolio = v2.Portfolio.model_validate(case["input"])
    for result in [_v2__calculate_portfolio.calculate(portfolio), calculate(portfolio)]:
        assert result == case["result"]
        assert json.dumps(result, allow_nan=False) == json.dumps(case["result"], allow_nan=False)
    assert portfolio.model_dump(mode="json") == case["dump"]


def test_original_template_and_coverage_content_order_and_freshness() -> None:
    assert json.dumps(templates()) == json.dumps(_BASELINE["templates"])
    assert json.dumps(coverage_matrix()) == json.dumps(_BASELINE["coverage"])
    first = templates()
    first.clear()
    assert templates() == _BASELINE["templates"]
    first_coverage = coverage_matrix()
    first_coverage.clear()
    assert coverage_matrix() == _BASELINE["coverage"]


def test_original_snapshot_http_state_machine_and_legacy_storage(tmp_path: Path) -> None:
    app = create_app(
        Settings(
            db_url=f"sqlite:///{tmp_path}/snapshots.db",
            auth_enabled=True,
            registration_enabled=True,
            require_mfa=False,
            require_verified_email=False,
            cookie_secure=False,
        )
    )
    try:
        with TestClient(app) as a, TestClient(app) as b:
            clients = {"a": a, "b": b}
            for i, (step, expected) in enumerate(
                zip(_BASELINE["steps"], _BASELINE["http"], strict=True)
            ):
                if i == 2:
                    for who, client in clients.items():
                        response = client.post(
                            "/api/auth/register",
                            json={
                                "email": f"pre7d-{who}@example.org",
                                "password": "long safe password 123",
                                "workspace": f"pre7d-{who}",
                            },
                        )
                        assert response.status_code == 201, response.text
                client = clients[step["client"]]
                response = (
                    client.request(step["method"], step["url"], json=step["input"])
                    if step["input"] is not None
                    else client.request(step["method"], step["url"])
                )
                actual = {
                    "status": response.status_code,
                    "content_type": response.headers.get("content-type"),
                    "body": response.json(),
                }
                assert actual == expected, (i, step["url"], response.text)
                assert json.dumps(actual) == json.dumps(expected)
    finally:
        app.state.database.engine.dispose()
