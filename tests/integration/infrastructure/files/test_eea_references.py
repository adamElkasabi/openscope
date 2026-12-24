from __future__ import annotations

import pytest

from openscope.infrastructure.files.factor_importers import eea
from openscope.shared.errors import FactorError
from openscope.shared.reporting import Scope, Scope2Method
from tests.support.builders.eea.constants import FIGURE


def test_parse() -> None:
    r = eea.parse(FIGURE)
    ids = {f.factor_id: f for f in r.factors}
    assert set(ids) == {"EEA-2023-SE", "EEA-2024-SE", "EEA-2025-SE", "EEA-2023-EU27",
                        "EEA-2024-EU27", "EEA-2025-EU27", "EEA-2023-DE", "EEA-2024-DE"}  # fmt: skip
    assert r.unknown_countries == ["Atlantis"] and r.countries == 3
    assert r.years == [2023, 2024, 2025] and r.estimated_year == 2025  # 2014 < FIRST_YEAR
    de = ids["EEA-2024-DE"]
    assert de.co2e_kg == pytest.approx(0.291) and de.gwp_basis == "AR5"
    assert de.scope == Scope.SCOPE_2 and de.scope2_method == Scope2Method.LOCATION_BASED
    assert de.region == "DE" and de.energy_kwh_per_unit == 1
    assert ids["EEA-2024-EU27"].name == "Electricity: grid average, EU-27 average"
    assert "early estimate" in (ids["EEA-2025-SE"].notes or "")
    assert "early estimate" not in (ids["EEA-2024-SE"].notes or "")


def test_parse_rejects_other_json() -> None:
    with pytest.raises(FactorError, match="dataSources"):
        eea.parse({"title": "not a figure"})
