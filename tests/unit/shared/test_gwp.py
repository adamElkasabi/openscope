"""GWP lookup behavior, reference cases and historical import compatibility."""

import pickle

import pytest

from openscope.shared import gwp
from openscope.shared import gwp as legacy__gwp
from openscope.shared.errors import GWPError


@pytest.mark.parametrize(
    ("basis", "gas", "expected"),
    [
        ("AR5", "CH4", 28),
        ("AR5", "N2O", 265),
        ("AR6", "CH4", 29.8),
        ("AR6", "CH4_FOSSIL", 29.8),
        ("AR6", "CH4_BIOGENIC", 27.0),
        ("AR6", "N2O", 273),
        ("AR5", "HFC-134A", 1300),
        ("AR6", "HFC-134A", 1530),
        ("AR5", "CO2E", 1),
        ("AR6", "CO2E", 1),
    ],
)
def test_existing_reference_values(basis: str, gas: str, expected: float) -> None:
    assert gwp.gwp(gas, basis) == expected
    assert gwp.gwp(f" {gas.lower()} ", gwp.GWPSet(basis)) == expected


@pytest.mark.parametrize("basis", list(gwp.GWPSet))
def test_supported_gases_returns_isolated_sorted_list(basis: gwp.GWPSet) -> None:
    gases = gwp.supported_gases(basis)
    expected = list(gases)
    assert gases == sorted(set(gases))
    assert len(gases) == 20
    assert all(gwp.gwp(gas, basis) > 0 for gas in gases)
    gases.clear()
    assert gwp.supported_gases(basis) == expected


def test_missing_gas_and_invalid_basis_keep_distinct_error_contracts() -> None:
    with pytest.raises(GWPError, match="No GWP for gas 'unknown' in AR6"):
        gwp.gwp("unknown")
    with pytest.raises(ValueError, match="not a valid GWPSet"):
        gwp.gwp("CO2", "AR7")
    with pytest.raises(ValueError, match="not a valid GWPSet"):
        gwp.supported_gases("ar6")


def test_legacy_gwp_exports_and_pickle_resolution() -> None:
    for name in gwp.__all__:
        assert getattr(legacy__gwp, name) is getattr(gwp, name)
    assert pickle.loads(pickle.dumps(gwp.GWPSet.AR6)) is gwp.GWPSet.AR6
    with pytest.raises(ModuleNotFoundError, match="openscope.gwp"):
        pickle.loads(b"copenscope.gwp\nGWPSet\n.")
