"""Controlled supplier lifecycle, independent allocation cases and secure rejection tests."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from support_resources import release_application_test_resources
from support_suppliers import (
    build_setup,
)
from support_types import SupplierSetup


@pytest.fixture
def setup(tmp_path: Path) -> Iterator[SupplierSetup]:
    try:
        yield build_setup(tmp_path)
    finally:
        release_application_test_resources()


def test_readme_package_runtime_versions_and_fork_links() -> None:
    import tomllib

    from openscope import __version__

    root = Path(__file__).resolve().parents[1]
    readme = (root / "README.md").read_text()
    metadata = tomllib.loads((root / "pyproject.toml").read_text())
    assert __version__ == metadata["project"]["version"] == "0.15.0"
    assert "v0.12" not in readme and "v" + __version__ in readme
    assert "https://github.com/adamElkasabi/openscope/actions/workflows/ci.yml/badge.svg" in readme
    assert "repo=https://github.com/adamElkasabi/openscope" in readme
    assert "SabawoonDaqiq8/openscope/actions" not in readme
    assert "MIT © Sabawoon Daqiq" in readme  # Original attribution is intentionally preserved.
