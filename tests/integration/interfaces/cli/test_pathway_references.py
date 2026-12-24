import json

import pytest

from openscope.interfaces.cli.main import main
from tests.support.builders.pathway.constants import EX


def test_demo_scenario_on_uk_demo_inventory(capsys: pytest.CaptureFixture[str]) -> None:
    rc = main(
        [
            "pathway", str(EX / "uk_demo_activities.csv"),
            "--scenario", str(EX / "pathway_demo_scenario.json"),
            "--dataset", "desnz-2025", "--gwp", "AR5", "--json", "--derive-cat3",
        ]
    )  # fmt: skip
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["base_tco2e"] == pytest.approx(650.0, abs=0.1)
    assert out["scope12"]["probability_meets_target"] == 1.0
    assert (
        out["scope3"]["probability_meets_target"] < 0.5
    )  # the demo plan under-delivers on Scope 3
    assert out["levers"][0]["id"] == "travel-policy"  # cheapest abatement first
