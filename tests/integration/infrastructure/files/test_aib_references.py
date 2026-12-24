from __future__ import annotations

from pathlib import Path

import pytest

from openscope.factors import FactorRegistry
from openscope.factors.domain.models import EmissionFactor
from openscope.infrastructure.files.factor_importers import aib
from openscope.shared.errors import FactorError
from openscope.shared.reporting import Scope, Scope2Method
from tests.support.builders.aib.constants import CO2, PRODUCTION, RESIDUAL
from tests.support.builders.aib.report import _report


def test_parse_builds_residual_and_production_factors() -> None:
    r = _report()
    ids = {f.factor_id: f for f in r.factors}
    assert set(ids) == {
        "AIB-2025-RM-DE", "AIB-2025-PM-DE", "AIB-2025-RM-FR", "AIB-2025-PM-FR", "AIB-2025-PM-AT"
    }  # fmt: skip
    assert r.residual == 2 and r.production == 3 and r.no_residual_mix == ["AT"]

    de = ids["AIB-2025-RM-DE"]
    assert de.gases == {"CO2": pytest.approx(0.70147)}
    assert de.scope == Scope.SCOPE_2 and de.scope2_method == Scope2Method.MARKET_BASED
    assert de.region == "DE" and de.energy_kwh_per_unit == 1
    assert de.supply_mix == pytest.approx((0.984, 0, 0.016))
    assert ids["AIB-2025-PM-DE"].scope2_method == Scope2Method.LOCATION_BASED

    # percent strings are read as fractions
    assert ids["AIB-2025-RM-FR"].supply_mix == pytest.approx((0.0431, 0.8583, 0.0986), abs=1e-4)
    assert sum(ids["AIB-2025-PM-FR"].supply_mix or ()) == pytest.approx(1)


def test_inconsistent_mix_is_left_out_not_guessed() -> None:
    bad = [*PRODUCTION[:1], ("DE", 430.0, 0.5, 0, 0.3, 304.94)]
    r = aib.parse(CO2[:2], RESIDUAL[:2], bad, 2025)
    pm = next(f for f in r.factors if f.factor_id == "AIB-2025-PM-DE")
    assert pm.supply_mix is None
    assert r.mix_not_reconciled and "DE production" in r.mix_not_reconciled[0]


def test_parse_rejects_unrecognised_sheets() -> None:
    with pytest.raises(FactorError, match="header"):
        aib.parse([("x", "y")], RESIDUAL, PRODUCTION, 2025)


def test_factor_csv_round_trips_mix(tmp_path: Path) -> None:
    out = tmp_path / "aib.csv"
    FactorRegistry(_report().factors).to_csv(out)
    back = FactorRegistry.from_csv(out).get("AIB-2025-RM-FR")
    assert back.supply_mix == pytest.approx((0.0431, 0.8583, 0.0986), abs=1e-4)


def test_partial_mix_rejected() -> None:
    with pytest.raises(ValueError, match="all of fossil"):
        EmissionFactor(factor_id="X", name="x", activity_unit="kWh", co2e_kg=0.1, source="t",
                       fossil_share=1.0)  # fmt: skip
