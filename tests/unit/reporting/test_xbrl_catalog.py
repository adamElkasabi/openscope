"""Independent catalog ownership, freshness and explicit supported-boundary checks."""

from typing import Any, cast

import pytest

from openscope.reporting.domain import xbrl_catalog as catalog
from openscope.reporting.domain import xbrl_coverage, xbrl_facts


def test_projection_copies_mapping_payloads_but_preserves_limitation_reference() -> None:
    first, second = catalog.catalog(), catalog.catalog()
    assert first is not second
    assert first["mappings"] is not second["mappings"]
    first["mappings"]["scope1"]["concept"] = "Changed projection only"
    assert second["mappings"]["scope1"]["concept"] == "GrossScope1GreenhouseGasEmissions"
    assert catalog.MAPPINGS["scope1"].concept == "GrossScope1GreenhouseGasEmissions"
    first["supported"].clear()
    first["supported_intensity_currencies"].clear()
    assert len(catalog.catalog()["supported"]) == 1
    assert len(catalog.catalog()["supported_intensity_currencies"]) == 25
    assert first["limitations"] is catalog.LIMITATIONS
    assert second["limitations"] is catalog.LIMITATIONS


def test_mapping_default_units_dimensions_and_biogenic_boundary() -> None:
    mapping = catalog.Mapping("Synthetic")
    assert (mapping.source_unit, mapping.export_unit, mapping.scale, mapping.decimals) == (
        "tCO2e",
        "tCO2e",
        "1",
        3,
    )
    assert mapping.dimensions == () and mapping.note == ""
    assert "biogenic" not in catalog.MAPPINGS
    assert "biogenic" in catalog.UNMAPPED
    for scope in range(1, 4):
        mapping = catalog.MAPPINGS[f"biogenic_scope{scope}"]
        assert mapping.source_unit == "tCO2" and mapping.export_unit == "tCO2e"
        assert mapping.scale == "1" and "CO2 only: GWP=1" in mapping.note
    assert len(catalog.CATEGORY_MEMBERS) == 15
    for index, member in enumerate(catalog.CATEGORY_MEMBERS, 1):
        assert catalog.MAPPINGS[f"scope3_cat_{index}"].dimensions == (
            (catalog.CATEGORY_AXIS, member),
        )


def test_native_coverage_and_exporter_observe_one_shared_mapping_registry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    exporter_mappings = vars(xbrl_facts)["MAPPINGS"]
    assert exporter_mappings is vars(xbrl_coverage)["MAPPINGS"] is catalog.MAPPINGS
    monkeypatch.setitem(catalog.MAPPINGS, "synthetic", catalog.Mapping("Synthetic"))
    assert exporter_mappings["synthetic"] is catalog.MAPPINGS["synthetic"]
    assert "synthetic" in catalog.catalog()["mappings"]


def test_catalog_does_not_expand_taxonomy_support_or_claim_compliance() -> None:
    value = catalog.catalog()
    supported = cast(list[dict[str, Any]], value["supported"])
    assert [profile["id"] for profile in supported] == ["esrs-set1-2024"]
    assert [profile["id"] for profile in value["unsupported"]] == ["esrs-revised-draft-2026"]
    assert any(
        "not all ESRS disclosures or a filing-compliant report" in s for s in value["limitations"]
    )
    assert len(catalog.PACKAGE_SHA256) == len(catalog.UTR_SHA256) == 64
