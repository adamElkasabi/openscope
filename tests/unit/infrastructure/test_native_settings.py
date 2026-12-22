"""Native Settings are still a mutable dataclass with deliberately minimal parsing."""

import os
from pathlib import Path
from unittest.mock import patch

from openscope.infrastructure.system import settings


def test_programmatic_constructor_does_not_read_environment_or_share_lists() -> None:
    with patch.object(os, "environ", {"OPENSCOPE_DB_URL": "must-not-read"}):
        one, two = settings.Settings(), settings.Settings()
    assert one.db_url == "sqlite:///./openscope.db"
    one.datasets.append("native")
    one.rule_files.append(Path("native.csv"))
    assert "native" not in two.datasets and two.rule_files == []


def test_native_demo_root_matches_historical_repository_or_installed_layout() -> None:
    assert Path(settings.__file__).resolve().parents[4] / "examples" == settings._REPO_EXAMPLES


def test_paths_keep_order_duplicates_and_unexpanded_values() -> None:
    assert settings._paths(" a.csv, a.csv, ~, ${HOME}, , relative/ ") == [
        Path("a.csv"),
        Path("a.csv"),
        Path("~"),
        Path("${HOME}"),
        Path("relative"),
    ]
