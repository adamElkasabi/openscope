from openscope import (
    EmissionFactor,
)
from tests.support.paths import REPO_ROOT

EX = REPO_ROOT / "examples"
F = EmissionFactor(factor_id="F", name="f", activity_unit="kWh", co2e_kg=1.0, source="test")
