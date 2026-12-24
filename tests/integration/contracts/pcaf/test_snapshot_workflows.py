"""Snapshot use-case ordering and failure behavior without SQLAlchemy or HTTP."""

import json
from typing import Any

import pytest

from openscope.pcaf.application import snapshots
from openscope.pcaf.application.ports import FrozenValuationConflict
from openscope.pcaf.schemas import v1, v2
from tests.support.paths import REPO_ROOT


class Store:
    def __init__(self) -> None:
        self.events: list[object] = []
        self.conflict = False
        self.saved: dict[str, Any] | None = None

    def check_frozen_valuations(self, body: v2.Portfolio, *, reserve: bool) -> None:
        self.events.append(("check", reserve, body))
        if self.conflict:
            raise FrozenValuationConflict("Original frozen baseline conflict")

    def save_snapshot(self, data: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
        self.events.append("commit")
        self.saved = {"id": 1, "data": data, "result": result}
        return self.saved

    def list_snapshots(self) -> list[dict[str, Any]]:
        self.events.append("list")
        return [self.saved] if self.saved else []

    def get_snapshot(self, portfolio_id: int) -> dict[str, Any] | None:
        self.events.append(("get", portfolio_id))
        return self.saved if portfolio_id == 1 else None


def _current() -> v2.Portfolio:
    refs = json.loads(((REPO_ROOT / "tests") / "reference/pcaf_v2_cases.json").read_text())
    return v2.Portfolio.model_validate(refs[0]["portfolio"])


def test_v2_save_reserves_normalizes_rechecks_calculates_then_commits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = _current()
    store = Store()
    expected = {"original": "result"}
    original_dump = v2.Portfolio.model_dump

    def dump(self: v2.Portfolio, **kwargs: Any) -> dict[str, Any]:
        store.events.append("normalize")
        return original_dump(self, **kwargs)

    def calculate(value: v1.Portfolio | v2.Portfolio) -> dict[str, Any]:
        assert value is body
        store.events.append("calculate")
        return expected

    monkeypatch.setattr(v2.Portfolio, "model_dump", dump)
    monkeypatch.setattr(snapshots, "calculate_portfolio", calculate)
    result = snapshots.save_snapshot(body, store)
    assert result is store.saved and result["result"] is expected
    assert store.events == [
        ("check", True, body),
        "normalize",
        ("check", False, body),
        "calculate",
        "commit",
    ]


def test_dry_calculation_checks_but_never_reserves_or_commits() -> None:
    body = _current()
    store = Store()
    snapshots.calculate_snapshot(body, store)
    assert store.events == [("check", False, body)]


@pytest.mark.parametrize("save", [False, True])
def test_conflicting_baseline_never_calculates_or_saves(save: bool) -> None:
    store = Store()
    store.conflict = True
    body = _current()
    with pytest.raises(FrozenValuationConflict, match="Original frozen baseline conflict"):
        (snapshots.save_snapshot if save else snapshots.calculate_snapshot)(body, store)
    assert store.events == [("check", save, body)]
    assert store.saved is None


def test_failed_calculation_never_commits_pending_reservations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = _current()
    store = Store()

    def fail(value: v1.Portfolio | v2.Portfolio) -> dict[str, Any]:
        raise RuntimeError("Synthetic calculation failure")

    monkeypatch.setattr(snapshots, "calculate_portfolio", fail)
    with pytest.raises(RuntimeError, match="Synthetic calculation failure"):
        snapshots.save_snapshot(body, store)
    assert store.events == [("check", True, body), ("check", False, body)]
    assert store.saved is None


def test_list_and_get_return_stored_results_without_recalculation() -> None:
    store = Store()
    body = _current()
    result = snapshots.save_snapshot(body, store)
    store.events.clear()
    assert snapshots.list_snapshots(store) == [result]
    assert snapshots.get_snapshot(1, store) is result
    assert snapshots.get_snapshot(99, store) is None
    assert store.events == ["list", ("get", 1), ("get", 99)]


def test_legacy_save_never_checks_or_reserves_v2_baselines() -> None:
    body = v1.Portfolio(
        name="Historical",
        reporting_year=2025,
        currency="EUR",
        exposures=[
            v1.Exposure(
                id="legacy",
                name="Borrower",
                asset_class="business_loans_unlisted_equity",
                outstanding_amount=100,
                denominator_type="total_equity_plus_debt",
                denominator_amount=1000,
                scope1_tco2e=1000,
                scope2_tco2e=200,
                scope3_tco2e=None,
                data_quality_score=2,
                emissions_year=2025,
                source="Synthetic source",
            )
        ],
    )
    store = Store()
    result = snapshots.save_snapshot(body, store)
    assert store.events == ["commit"]
    assert result["result"]["schema_version"] == 1
    assert result["result"]["calculation_complete"] is False
