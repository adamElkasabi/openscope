"""Existing pure valuation component, denominator and asset/date boundary policies.

No schema/framework imports, FX lookup, attribution capping, template I/O or
persistence. Callers supply already parsed values and the existing currency set.
"""

from collections.abc import Container
from datetime import date
from typing import Protocol

__all__ = [
    "ValuationInputs",
    "denominator_value",
    "validate_valuation",
    "validate_valuation_boundary",
]


class ValuationInputs(Protocol):
    """Read-only fields actually consumed from an existing valuation, without copying it.

    The value method preserves existing lazy validation and subclass dispatch.
    This is one structural input contract, not a repository or runtime DTO layer.
    """

    @property
    def basis(self) -> str:
        """Existing valuation basis identifier."""
        ...

    @property
    def currency(self) -> str:
        """Explicit valuation currency."""
        ...

    @property
    def as_of(self) -> date:
        """Actual date of the financial valuation."""
        ...

    @property
    def amount(self) -> float | None:
        """Explicit scalar denominator when applicable."""
        ...

    @property
    def equity(self) -> float | None:
        """Book equity, including the existing signed inputs."""
        ...

    @property
    def debt(self) -> float | None:
        """Explicit debt component."""
        ...

    @property
    def common_market_cap(self) -> float | None:
        """Explicit common-share market capitalization."""
        ...

    @property
    def preferred_market_cap(self) -> float | None:
        """Explicit preferred-share market capitalization."""
        ...

    @property
    def minority_interest(self) -> float | None:
        """Explicit minority-interest component."""
        ...

    @property
    def fallback_reason(self) -> str | None:
        """Explicit reason for an allowed fallback basis."""
        ...

    @property
    def first_accounting_date(self) -> date | None:
        """Original first accounting date for frozen property values."""
        ...

    def value(self) -> float:
        """Return the existing denominator through the caller's value method."""
        ...


def denominator_value(valuation: ValuationInputs) -> float:
    """Calculate the existing denominator in its own currency.

    Args:
        valuation: Parsed valuation fields, read without mutation or copying.

    Returns:
        Original EVIC sum, nonnegative book equity plus debt, or scalar amount.
    """
    if valuation.basis == "evic":
        return sum(
            getattr(valuation, k) or 0
            for k in ("common_market_cap", "preferred_market_cap", "debt", "minority_interest")
        )
    if valuation.basis in {"total_equity_plus_debt", "project_equity_plus_debt"}:
        return max(valuation.equity or 0, 0) + (valuation.debt or 0)
    return valuation.amount or 0


def validate_valuation(valuation: ValuationInputs, currencies: Container[str]) -> None:
    """Validate existing components, positive denominator and fallback evidence.

    Args:
        valuation: Parsed valuation whose value method is called at the original point.
        currencies: Existing recognized currency collection, supplied explicitly.

    Raises:
        ValueError: If an original component/currency/fallback/date rule fails.
    """
    if valuation.currency not in currencies:
        raise ValueError("Unsupported valuation currency")
    parts = {"equity", "debt", "common_market_cap", "preferred_market_cap", "minority_interest"}
    if valuation.basis == "evic":
        required = {"debt", "common_market_cap", "preferred_market_cap", "minority_interest"}
    elif valuation.basis in {"total_equity_plus_debt", "project_equity_plus_debt"}:
        required = {"equity", "debt"}
    else:
        required = set()
    if required:
        if valuation.amount is not None or any(getattr(valuation, k) is None for k in required):
            raise ValueError("Supply explicit valuation components, not a parallel total")
    elif valuation.amount is None:
        raise ValueError("This valuation basis requires a positive amount")
    if any(getattr(valuation, k) is not None for k in parts - required):
        raise ValueError("Valuation contains components not applicable to its basis")
    if valuation.value() < 1e-12:
        raise ValueError("Attribution denominator must be positive after equity adjustment")
    fallback = valuation.basis in {
        "total_assets",
        "project_value_at_origination",
        "latest_property_value_frozen",
    }
    if fallback != (valuation.fallback_reason is not None):
        raise ValueError("Fallback reason is required only for fallback valuation bases")
    if valuation.basis == "latest_property_value_frozen":
        if (
            valuation.first_accounting_date is None
            or valuation.as_of > valuation.first_accounting_date
        ):
            raise ValueError("Frozen property value needs its original first accounting date")
    elif valuation.first_accounting_date is not None:
        raise ValueError("First accounting date applies only to frozen property fallback")


def validate_valuation_boundary(
    valuation: ValuationInputs,
    *,
    exposure_date: date,
    origination_date: date,
    asset_kind: str,
    listed: bool = False,
) -> None:
    """Validate the original asset-specific basis and valuation-date boundaries.

    Args:
        valuation: Parsed valuation with existing component validation applied.
        exposure_date: Actual date of the outstanding balance.
        origination_date: Original exposure origination date.
        asset_kind: Already validated company/project/building/vehicle/sovereign kind.
        listed: Existing company listing status; unused for other kinds.

    Raises:
        ValueError: If future dates, basis, origination or first-accounting rules fail.
    """
    if valuation.as_of > exposure_date:
        raise ValueError("Valuation cannot be future-dated")
    if asset_kind == "company":
        allowed = {"evic"} if listed else {"total_equity_plus_debt", "total_assets"}
    elif asset_kind == "project":
        allowed = {
            "project_equity_plus_debt",
            "total_assets",
            "project_value_at_origination",
        }
    elif asset_kind == "building":
        allowed = {"property_value_at_origination", "latest_property_value_frozen"}
    elif asset_kind == "vehicle":
        allowed = {"vehicle_value_at_origination"}
    else:
        allowed = {"ppp_adjusted_gdp"}
    if valuation.basis not in allowed:
        raise ValueError(f"Asset requires valuation basis in {sorted(allowed)}")
    if valuation.basis.endswith("at_origination") and valuation.as_of != origination_date:
        raise ValueError("Origination valuation must retain its actual origination date")
    if valuation.first_accounting_date and valuation.first_accounting_date > exposure_date:
        raise ValueError("First accounting date cannot be after reporting")
