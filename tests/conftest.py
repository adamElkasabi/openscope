"""Release dependency-closure cycles between API tests in memory-limited CI containers."""

from __future__ import annotations

import gc
from collections.abc import Iterator

import pytest


@pytest.fixture(autouse=True)
def release_api_test_apps(request: pytest.FixtureRequest) -> Iterator[None]:
    yield
    # App factories close over registries and routers; stale cycles retain ~9k factors
    # per test. This only affects tests, not application behavior or acceptance criteria.
    if hasattr(request.module, "create_app"):
        gc.collect()
