from __future__ import annotations

from tests.support.paths import REPO_ROOT


def test_readme_package_runtime_versions_and_fork_links() -> None:
    import tomllib

    from openscope import __version__

    root = REPO_ROOT
    readme = (root / "README.md").read_text()
    metadata = tomllib.loads((root / "pyproject.toml").read_text())
    assert __version__ == metadata["project"]["version"] == "0.15.0"
    assert "v0.12" not in readme and "v" + __version__ in readme
    assert "https://github.com/adamElkasabi/openscope/actions/workflows/ci.yml/badge.svg" in readme
    assert "repo=https://github.com/adamElkasabi/openscope" in readme
    assert "SabawoonDaqiq8/openscope/actions" not in readme
    assert "MIT © Sabawoon Daqiq" in readme  # Original attribution is intentionally preserved.
