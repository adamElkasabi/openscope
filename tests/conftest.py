"""Compose pure unit tests separately from explicitly owned integration resources."""

from collections.abc import Iterator

import pytest


@pytest.fixture(autouse=True)
def integration_resource_ownership(request: pytest.FixtureRequest) -> Iterator[None]:
    """Close integration resources before cache eviction; never import adapters for units."""
    if "integration" not in request.node.path.parts:
        yield
        return
    from tests.support.framework.ownership import managed_integration_resources

    with managed_integration_resources():
        yield
