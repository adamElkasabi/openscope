import json
from types import SimpleNamespace
from typing import Any


def reply(results: list[dict[str, Any]], stop_reason: str = "end_turn") -> Any:
    return SimpleNamespace(
        stop_reason=stop_reason,
        content=[SimpleNamespace(type="text", text=json.dumps({"results": results}))],
        usage=SimpleNamespace(
            input_tokens=100, output_tokens=50, cache_read_input_tokens=900,
            cache_creation_input_tokens=0,
        ),
    )  # fmt: skip
