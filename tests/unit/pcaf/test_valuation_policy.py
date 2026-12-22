"""Valuation policy tested independently of Pydantic, calculators and persistence."""

from dataclasses import dataclass, replace
from datetime import date

import pytest

from openscope.pcaf.domain.valuation import (
    denominator_value,
    validate_valuation,
    validate_valuation_boundary,
)

_DAY = date(2020, 1, 1)
_REPORT = date(2024, 12, 31)


@dataclass(frozen=True)
class Inputs:
    basis: str = "total_equity_plus_debt"
    currency: str = "EUR"
    as_of: date = _DAY
    amount: float | None = None
    equity: float | None = 200
    debt: float | None = 800
    common_market_cap: float | None = None
    preferred_market_cap: float | None = None
    minority_interest: float | None = None
    fallback_reason: str | None = None
    first_accounting_date: date | None = None

    def value(self) -> float:
        return denominator_value(self)


def test_book_equity_adjustment_and_exact_threshold() -> None:
    value = Inputs(equity=-500, debt=1000)
    validate_valuation(value, {"EUR"})
    assert denominator_value(value) == 1000
    assert value == Inputs(equity=-500, debt=1000)
    validate_valuation(Inputs(equity=0, debt=1e-12), {"EUR"})
    with pytest.raises(
        ValueError, match="^Attribution denominator must be positive after equity adjustment$"
    ):
        validate_valuation(Inputs(equity=-500, debt=1e-13), {"EUR"})


def test_evic_preserves_component_summation_order() -> None:
    value = Inputs(
        basis="evic",
        equity=None,
        common_market_cap=1e16,
        preferred_market_cap=1,
        debt=1,
        minority_interest=1,
    )
    validate_valuation(value, {"EUR"})
    assert denominator_value(value) == sum([1e16, 1, 1, 1]) == 1e16


@pytest.mark.parametrize(
    ("value", "message"),
    [
        (Inputs(currency="XXX", amount=1), "Unsupported valuation currency"),
        (Inputs(amount=1), "Supply explicit valuation components, not a parallel total"),
        (Inputs(debt=None), "Supply explicit valuation components, not a parallel total"),
        (Inputs(common_market_cap=1), "Valuation contains components not applicable to its basis"),
        (
            Inputs(fallback_reason="unexpected"),
            "Fallback reason is required only for fallback valuation bases",
        ),
        (
            Inputs(first_accounting_date=_DAY),
            "First accounting date applies only to frozen property fallback",
        ),
    ],
)
def test_component_failures_and_order(value: Inputs, message: str) -> None:
    with pytest.raises(ValueError) as caught:
        validate_valuation(value, {"EUR"})
    assert str(caught.value) == message


@pytest.mark.parametrize(
    "basis", ["total_assets", "project_value_at_origination", "latest_property_value_frozen"]
)
def test_fallback_evidence_and_frozen_date(basis: str) -> None:
    value = Inputs(basis=basis, equity=None, debt=None, amount=1000)
    with pytest.raises(
        ValueError, match="^Fallback reason is required only for fallback valuation bases$"
    ):
        validate_valuation(value, {"EUR"})
    value = replace(value, fallback_reason="Explicit evidence")
    if basis == "latest_property_value_frozen":
        with pytest.raises(
            ValueError, match="^Frozen property value needs its original first accounting date$"
        ):
            validate_valuation(value, {"EUR"})
        with pytest.raises(
            ValueError, match="^Frozen property value needs its original first accounting date$"
        ):
            validate_valuation(replace(value, first_accounting_date=date(2019, 1, 1)), {"EUR"})
        value = replace(value, first_accounting_date=_DAY)
    validate_valuation(value, {"EUR"})


@pytest.mark.parametrize(
    ("kind", "listed", "allowed"),
    [
        ("company", True, {"evic"}),
        ("company", False, {"total_equity_plus_debt", "total_assets"}),
        (
            "project",
            False,
            {"project_equity_plus_debt", "total_assets", "project_value_at_origination"},
        ),
        ("building", False, {"property_value_at_origination", "latest_property_value_frozen"}),
        ("vehicle", False, {"vehicle_value_at_origination"}),
        ("sovereign", False, {"ppp_adjusted_gdp"}),
    ],
)
def test_asset_listing_basis_policy(kind: str, listed: bool, allowed: set[str]) -> None:
    for basis in allowed:
        validate_valuation_boundary(
            Inputs(basis=basis),
            exposure_date=_REPORT,
            origination_date=_DAY,
            asset_kind=kind,
            listed=listed,
        )
    with pytest.raises(ValueError) as caught:
        validate_valuation_boundary(
            Inputs(basis="wrong"),
            exposure_date=_REPORT,
            origination_date=_DAY,
            asset_kind=kind,
            listed=listed,
        )
    assert str(caught.value) == f"Asset requires valuation basis in {sorted(allowed)}"


@pytest.mark.parametrize(
    ("value", "message"),
    [
        (Inputs(basis="wrong", as_of=date(2025, 1, 1)), "Valuation cannot be future-dated"),
        (
            Inputs(basis="property_value_at_origination", as_of=date(2021, 1, 1)),
            "Origination valuation must retain its actual origination date",
        ),
        (
            Inputs(basis="latest_property_value_frozen", first_accounting_date=date(2025, 1, 1)),
            "First accounting date cannot be after reporting",
        ),
    ],
)
def test_date_boundary_failures_and_order(value: Inputs, message: str) -> None:
    with pytest.raises(ValueError) as caught:
        validate_valuation_boundary(
            value,
            exposure_date=_REPORT,
            origination_date=_DAY,
            asset_kind="building",
        )
    assert str(caught.value) == message


def test_component_validation_retains_lazy_value_dispatch() -> None:
    class CustomInputs(Inputs):
        def value(self) -> float:
            return 0

    with pytest.raises(
        ValueError, match="^Attribution denominator must be positive after equity adjustment$"
    ):
        validate_valuation(CustomInputs(), {"EUR"})


def test_schema_methods_delegate_without_replacing_objects(monkeypatch: pytest.MonkeyPatch) -> None:
    from openscope.pcaf.schemas import v2

    value = v2.Valuation(
        basis="total_equity_plus_debt",
        currency="EUR",
        as_of=_DAY,
        source="Explicit source",
        equity=200,
        debt=800,
    )
    seen: list[object] = []

    def validate(inputs: object, currencies: object) -> None:
        seen.append(inputs)
        assert currencies is v2.CURRENCIES

    monkeypatch.setattr(v2, "validate_valuation", validate)
    monkeypatch.setattr(v2, "denominator_value", lambda inputs: 42)
    assert v2.Valuation.model_validate(value) is value
    assert seen == [value]
    assert value.value() == 42
