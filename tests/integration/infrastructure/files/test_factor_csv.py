"""CSV parser, writer and resource-lifecycle regressions for factor adapters."""

from io import StringIO
from pathlib import Path

import pytest

from openscope.factors.domain.models import EmissionFactor
from openscope.factors.domain.registry import FactorRegistry
from openscope.infrastructure.files.factors import (
    load_factor_csv,
    read_factor_rows,
    write_factor_csv,
)
from openscope.shared.errors import FactorError

_HEADER = "factor_id,name,activity_unit,co2e_kg,source\n"


def test_roundtrip_preserves_gases_provenance_energy_and_upstream_links(tmp_path: Path) -> None:
    factor = EmissionFactor(
        factor_id="F-2025-A",
        name="test",
        activity_unit="kWh",
        gases={"CO2": 0.2, "HFC-134A": 0.001},
        gwp_basis="AR6",
        source="original-source",
        source_url="https://example.org/factor",
        status="custom",
        year=2025,
        scope=2,
        scope2_method="location_based",
        energy_kwh_per_unit=1,
        energy_source="electricity",
        biogenic_co2_kg=0.01,
        fossil_share=0.5,
        nuclear_share=0.2,
        renewable_share=0.3,
        cat3_factor_ids=("U1", "U2"),
    )
    path = tmp_path / "factors.csv"
    write_factor_csv(FactorRegistry([factor]), path, "source comment\nversion comment")
    assert path.read_bytes().startswith(b"# source comment\n# version comment\nfactor_id,")
    assert b"\r\n" not in path.read_bytes()
    loaded = load_factor_csv(str(path))
    assert type(loaded) is FactorRegistry and loaded.get(factor.factor_id) == factor


def test_parser_retains_case_trimming_and_comment_filtered_line_numbers() -> None:
    lines = [
        "# comment\n",
        "factor_id,name,activity_unit,other_gases,source\n",
        " X , Gas ,kg, hfc-134a=0.1 , publication \n",
    ]
    parsed = list(read_factor_rows(lines, "input"))
    assert parsed[0].factor_id == "X" and parsed[0].gases == {"HFC-134A": 0.1}
    assert parsed[0].source == "publication"
    with pytest.raises(FactorError, match="input:2: invalid factor row"):
        list(read_factor_rows(["# comment\n", _HEADER, "X,Bad,kWh,wrong,src\n"], "input"))


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        ("X,Good,kWh,1,src\nX,Duplicate,kWh,2,src\nY,Bad,kWh,wrong,src\n", "Duplicate factor_id"),
        ("X,Bad,kWh,wrong,src\n", "invalid factor row"),
    ],
)
def test_files_close_on_parse_or_duplicate_failure(
    rows: str,
    message: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stream = StringIO(_HEADER + rows)

    def open_stream(path: Path, *args: object, **kwargs: object) -> StringIO:
        return stream

    monkeypatch.setattr(Path, "open", open_stream)
    with pytest.raises(FactorError, match=message):
        load_factor_csv("failure.csv")
    assert stream.closed


def test_missing_files_and_empty_inputs_keep_explicit_behavior(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_factor_csv(tmp_path / "missing.csv")
    empty = tmp_path / "empty.csv"
    empty.write_text("", encoding="utf-8")
    assert len(load_factor_csv(empty)) == 0
