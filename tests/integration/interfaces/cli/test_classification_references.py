from pathlib import Path

import pytest

from openscope.interfaces.cli.main import main
from tests.support.builders.classify.constants import LABELS, LEDGER, RULES


def test_cli_classify_and_review_apply(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    review = tmp_path / "review.csv"
    rc = main(
        [
            "classify", str(LEDGER), "--dataset", "useeio-1.3", "--rules", str(RULES),
            "--out", str(review), "--labels", str(LABELS),
        ]
    )  # fmt: skip
    assert rc == 0
    assert '"auto_accept_precision": 1.0' in capsys.readouterr().out

    text = review.read_text().splitlines()
    header, body = text[0], text[1:]
    # reviewer accepts the airfare line that a rule classified, overrides one pending line
    edited = [header]
    for row in body:
        if row.startswith("AP-1004,"):
            row = row[: -len(",,,,")] + ",override,1,USEEIO-1.3-511210,SaaS"
        edited.append(row)
    review.write_text("\n".join(edited) + "\n")

    acts, audit, mem = tmp_path / "acts.csv", tmp_path / "audit.jsonl", tmp_path / "mem.json"
    rc = main(
        [
            "review-apply", str(review), "--dataset", "useeio-1.3", "--reviewer", "S. Daqiq",
            "--activities-out", str(acts), "--audit-log", str(audit), "--memory", str(mem),
        ]
    )  # fmt: skip
    assert rc == 0
    assert len(audit.read_text().splitlines()) == 1
    assert "cloudstack" in mem.read_text()
    assert main(["calculate", str(acts), "--dataset", "useeio-1.3"]) == 0
