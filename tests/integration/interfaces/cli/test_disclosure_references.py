from __future__ import annotations

from pathlib import Path

from openscope.interfaces.cli.main import main
from tests.support.builders.disclosure.constants import EX


def test_cli_exit_code_reflects_blockers(tmp_path: Path) -> None:
    out = tmp_path / "d.md"
    # demo_activities.csv uses illustrative factors -> blocker -> exit 1
    assert main(["disclose", str(EX / "demo_activities.csv"), "--out", str(out)]) == 1
    assert "illustrative-factors" in out.read_text()
    # UK demo uses only DESNZ reference factors -> exit 0
    assert (
        main(
            [
                "disclose",
                str(EX / "uk_demo_activities.csv"),
                "--dataset",
                "desnz-2025",
                "--year",
                "2025",
                "--format",
                "csv",
                "--out",
                str(out),
            ]
        )  # fmt: skip
        == 0
    )
