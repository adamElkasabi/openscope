from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.support.builders.suppliers import build_setup
from tests.support.contracts.types import SupplierSetup
from tests.support.framework.resources import release_application_test_resources


@pytest.fixture
def setup(tmp_path: Path) -> Iterator[SupplierSetup]:
    try:
        yield build_setup(tmp_path)
    finally:
        release_application_test_resources()
