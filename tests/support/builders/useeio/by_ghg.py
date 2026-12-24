from pathlib import Path

from tests.support.builders.useeio.constants import HEADER


def by_ghg(tmp_path: Path, rows: list[tuple[str, str, float]]) -> Path:
    p = tmp_path / "byghg.csv"
    body = "".join(
        f'{code},"Title {code}","{gas}","kg/2022 USD, purchaser price",0,0,{v},"X"\n'
        for code, gas, v in rows
    )
    p.write_text(HEADER + body)
    return p
