"""Factor validation, source data and shallow-freeze characterization tests."""

import pytest
from pydantic import ValidationError

from openscope.factors.domain.models import EmissionFactor, FactorStatus


def factor(**updates: object) -> EmissionFactor:
    values: dict[str, object] = {
        "factor_id": "MODEL-TEST",
        "name": "test",
        "activity_unit": "kWh",
        "source": "published-source",
        "gases": {"CO2": 0.2},
    }
    return EmissionFactor.model_validate(values | updates)


@pytest.mark.parametrize(
    ("updates", "message"),
    [
        ({"gases": {}, "co2e_kg": None}, "needs per-gas values or co2e_kg"),
        ({"gases": {"CO2": -1}}, "has negative values"),
        ({"co2e_kg": -1}, "has negative values"),
        ({"gases": {"CO2": float("nan")}}, "finite number"),
        ({"co2e_kg": float("inf")}, "finite number"),
        ({"fossil_share": 0.5}, "give all of fossil, nuclear and renewable"),
        ({"fossil_share": 0.2, "nuclear_share": 0.2, "renewable_share": 0.2}, "sum to 1"),
        ({"energy_kwh_per_unit": -1}, "greater than or equal to 0"),
        ({"biogenic_co2_kg": -1}, "greater than or equal to 0"),
        ({"fossil_share": 1.1}, "less than or equal to 1"),
    ],
)
def test_existing_factor_validation(updates: dict[str, object], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        factor(**updates)


def _set_attribute(value: object, name: str, replacement: object) -> None:
    setattr(value, name, replacement)


def test_factor_retains_provenance_mix_and_field_freeze() -> None:
    gases = {"CO2": 0.2}
    value = factor(
        gases=gases,
        fossil_share=0.5,
        nuclear_share=0.2,
        renewable_share=0.3,
        cat3_factor_ids=["UPSTREAM"],
        status="custom",
        source_url="https://example.org/source",
    )
    gases["CO2"] = 999
    assert value.gases == {"CO2": 0.2}
    assert value.supply_mix == (0.5, 0.2, 0.3)
    assert value.cat3_factor_ids == ("UPSTREAM",)
    assert value.status is FactorStatus.CUSTOM
    assert value.source == "published-source" and value.source_url == "https://example.org/source"
    with pytest.raises(ValidationError, match="frozen"):
        _set_attribute(value, "source", "changed")
    # Field-freeze is deliberately not labelled a deeply immutable audit snapshot.
    assert value.model_config["frozen"] is True
    assert factor().supply_mix is None
