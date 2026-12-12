"""Release cached dependency closures between independently constructed API tests."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from support_resources import release_application_test_resources


@pytest.fixture(autouse=True)
def release_api_test_apps(request: pytest.FixtureRequest) -> Iterator[None]:
    yield
    # Factory-local routes are held by FastAPI's process-wide classification caches.
    # Evict derived classifications, then collect; gc alone cannot remove strong roots.
    if hasattr(request.module, "create_app"):
        release_application_test_resources()
