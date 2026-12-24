import json
from typing import Any


def lines_in(kwargs: dict[str, Any]) -> list[str]:
    text = kwargs["messages"][0]["content"]
    payload = text.split("<ledger_lines>\n", 1)[1].split("\n</ledger_lines>", 1)[0]
    return [d["line_id"] for d in json.loads(payload)]
