from __future__ import annotations

import pytest

from openscope.reporting.application.build_disclosure import build
from openscope.reporting.domain.models import Framework
from openscope.shared.validation import Level
from tests.support.builders.disclosure.rows import rows
from tests.support.builders.reporting import period


def test_esrs_table_values_comparatives_and_intensity() -> None:
    d = build(
        period(100, 50, 200),
        prior=period(120, 60, 220, year=2024),
        base=period(150, 80, 250, year=2019),
        net_revenue=10_000_000,
        revenue_currency="EUR",
        ets_share=0.25,
    )
    r = rows(d)
    assert r["scope1"].current == pytest.approx(100)
    assert r["scope2_location"].current == pytest.approx(50)
    assert r["scope2_market"].current == pytest.approx(25)
    assert r["scope3_cat_6"].current == pytest.approx(200)
    assert r["total_location"].current == pytest.approx(350)
    assert r["total_market"].current == pytest.approx(325)
    assert r["scope1"].change_vs_prior == pytest.approx(100 / 120 - 1)
    assert r["scope1"].change_vs_base == pytest.approx(100 / 150 - 1)
    assert r["scope1_ets"].current == pytest.approx(25)
    assert r["intensity_market"].current == pytest.approx(325 / 10)  # per million EUR
    assert "EUR" in r["intensity_market"].unit
    assert (d.reporting_year, d.prior_year, d.base_year) == (2025, 2024, 2019)
    assert d.ready


def test_issb_table_has_no_esrs_only_rows() -> None:
    d = build(period(1, 1, 1), framework=Framework.ISSB)
    keys = set(rows(d))
    assert {"scope1", "scope2_location", "scope2_market", "scope3"} <= keys
    assert not keys & {"scope1_ets", "total_market", "intensity_location"}
    assert all(r.reference.startswith("IFRS S2") for r in d.rows)
    assert not any(c.code == "net-revenue" for c in d.checks)


def test_readiness_checks() -> None:
    d = build(period(10, 10, 10, factor="I", gwp="AR5", market=False), calculation_errors=2)
    codes = {c.code: c.level for c in d.checks}
    assert codes["illustrative-factors"] == Level.BLOCKER
    assert codes["calculation-errors"] == Level.BLOCKER
    assert codes["gwp-version"] == Level.WARNING
    assert codes["scope2-market-fallback"] == Level.WARNING
    assert codes["net-revenue"] == Level.WARNING
    assert codes["scope3-categories"] == Level.INFO
    assert not d.ready
    assert [c.level for c in d.checks] == sorted(
        (c.level for c in d.checks), key=[Level.BLOCKER, Level.WARNING, Level.INFO].index
    )


def test_basis_of_preparation_mentions_sources_and_gwp() -> None:
    d = build(period(1, 1, 1, gwp="AR6"))
    text = " ".join(d.basis)
    assert "AR6" in text and "Ref DB" in text and "GHG Protocol" in text
