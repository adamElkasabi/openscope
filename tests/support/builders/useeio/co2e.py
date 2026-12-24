from pathlib import Path

from tests.support.builders.useeio.constants import HEADER


def co2e(tmp_path: Path, rows: list[tuple[str, float]]) -> Path:
    p = tmp_path / "co2e.csv"
    body = "".join(
        f'{code},"Title {code}","All GHGs","kg CO2e/2022 USD, purchaser price",{v},0,{v},"X"\n'
        for code, v in rows
    )
    p.write_text(HEADER + body)
    return p
