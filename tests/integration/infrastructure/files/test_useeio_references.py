from pathlib import Path

import pytest

from openscope.infrastructure.files.factor_importers import useeio
from openscope.shared.errors import FactorError
from openscope.shared.gwp import gwp
from tests.support.builders.useeio.by_ghg import by_ghg
from tests.support.builders.useeio.co2e import co2e


def test_per_gas_import_and_reconciliation(tmp_path: Path) -> None:
    g = by_ghg(
        tmp_path,
        [
            ("100001", "Carbon dioxide", 0.5),
            ("100001", "Methane", 0.001),
            ("100001", "HFCs and PFCs, unspecified", 0.002),
            ("100002", "Carbon dioxide", 0.5),
        ],
    )
    c = co2e(tmp_path, [("100001", 0.5 + 0.001 * 28 + 0.002), ("100002", 0.9)])
    rep = useeio.import_factors(g, c)
    f1, f2 = rep.factors
    assert f1.factor_id == "USEEIO-1.3-100001" and f1.activity_unit == "USD"
    assert f1.gases == {"CO2": 0.5, "CH4": 0.001, "CO2E": 0.002}
    assert f1.year == 2022 and f1.region == "US"
    # 100002 does not reconcile (0.5 vs 0.9) -> published CO2e with AR5 basis
    assert f2.co2e_kg == 0.9 and f2.gwp_basis == "AR5" and not f2.gases
    assert rep.per_gas == 1 and rep.unreconciled == ["100002"]


def test_unknown_gas_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(FactorError, match="Unknown gases"):
        useeio.import_factors(by_ghg(tmp_path, [("1", "Unobtainium", 1.0)]))


def test_not_an_epa_file(tmp_path: Path) -> None:
    p = tmp_path / "x.csv"
    p.write_text("a,b\n1,2\n")
    with pytest.raises(FactorError, match="not an EPA"):
        useeio.import_factors(p)


def test_every_epa_gas_has_a_gwp_in_both_sets() -> None:
    for gas in useeio.GAS_MAP.values():
        assert gwp(gas, "AR5") > 0 and gwp(gas, "AR6") > 0


def test_sf6_ar6_value() -> None:
    assert gwp("SF6", "AR6") == 25200  # IPCC AR6 WG1 Table 7.SM.7
